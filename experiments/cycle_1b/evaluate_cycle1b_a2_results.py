"""Cycle 1B-A2 CPU Integrated Evaluator & Single-Source Scorer.

Reads recovered Colab T4 inference outputs (results/cycle_1b_a2_colab/),
validates SHA-256 integrity against experiments/cycle_1b/cycle1b_a2_eval_manifest.json,
parses raw LLM outputs, computes 10-seed stats + 95% t-CIs (df=9) + paired differences
+ G_factorized against CTRL-06G, and scores predictions/cycle1b_a2_predictions.json
using single-source thresholds (zero hardcoded thresholds).

Supports `--dry-run-selftest` to validate parsing, aggregation, and 5-way scoring
using temporary in-memory/tempdir dummy outputs (cleaned up automatically).

Invariant: AST assert == 0, CPU-only, append-only.
"""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import gzip
import hashlib
import json
import math
from pathlib import Path
import re
import subprocess
import sys
import tempfile
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from src.common_metrics import (
    chance_corrected_accuracy,
    seed_summary_stats,
    wilson_ci_95,
)

MANIFEST_PATH = REPO_ROOT / "experiments" / "cycle_1b" / "cycle1b_a2_eval_manifest.json"
COMPACT_GZ_PATH = REPO_ROOT / "experiments" / "cycle_1b" / "cycle1b_a2_prompts_compact.json.gz"
PRED_PATH = REPO_ROOT / "predictions" / "cycle1b_a2_predictions.json"
DEFAULT_COLAB_DIR = REPO_ROOT / "results" / "cycle_1b_a2_colab"
DEFAULT_OUT_JSON = REPO_ROOT / "results" / "cycle_1b" / "cycle1b_a2_llm_evaluation_results.json"

MODEL_SLUGS = ["qwen25_1p5b", "smollm2_1p7b"]
CONDITIONS = ["COND-1", "COND-2", "COND-3", "COND-4"]
K_VALUES = [0, 8, 16, 32]
SEEDS = [201, 202, 203, 204, 205, 206, 207, 208, 209, 210]
T_CRIT_DF9 = 2.2621571627409915
CHANCE_16 = 1.0 / 16.0

PAIR_RE = re.compile(r"A\s*=\s*([0-3])\s*,\s*B\s*=\s*([0-3])")
LABEL_RE = re.compile(r"\bC(0[0-9]|1[0-5])\b")


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        while True:
            chunk = f.read(65536)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest()


def t_ci_95(values: list[float]) -> list[float]:
    st = seed_summary_stats(values)
    n = len(values)
    if n < 2:
        return [st["mean"], st["mean"]]
    t_crit = T_CRIT_DF9 if n == 10 else 1.959963984540054
    half = t_crit * (st["std"] / math.sqrt(n))
    return [st["mean"] - half, st["mean"] + half]


def parse_prediction(raw_text: str, output_mode: str) -> dict[str, Any]:
    if output_mode == "OUT-PAIR":
        m = PAIR_RE.search(raw_text)
        if m is None:
            return {"valid": False, "a": None, "b": None, "y": None}
        pa, pb = int(m.group(1)), int(m.group(2))
        return {"valid": True, "a": pa, "b": pb, "y": 4 * pa + pb}
    m = LABEL_RE.search(raw_text)
    if m is None:
        return {"valid": False, "a": None, "b": None, "y": None}
    py = int(m.group(1))
    return {"valid": True, "a": py // 4, "b": py % 4, "y": py}


def evaluate_directory(colab_dir: Path, manifest: dict[str, Any], pred_cfg: dict[str, Any]) -> dict[str, Any]:
    expected_gz_sha = manifest["prompts_compact_gz_sha256"]
    ctrl06g_ref = manifest["ctrl06g_reference_summary"]

    model_reports: dict[str, Any] = {}
    all_sha_ok = True
    complete_models = 0
    double_count_errors = 0
    k0_task_a_na_all = True

    for slug in MODEL_SLUGS:
        meta_path = colab_dir / f"{slug}_run_metadata.json"
        if not meta_path.exists():
            model_reports[slug] = {"status": "MISSING_METADATA"}
            all_sha_ok = False
            continue
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
        if meta.get("prompts_compact_gz_sha256") != expected_gz_sha:
            all_sha_ok = False

        cond_results: dict[str, Any] = {}
        total_items_model = 0
        all_conds_ok = True

        for cid in CONDITIONS:
            ckpt_path = colab_dir / f"{slug}_{cid}.json.gz"
            if not ckpt_path.exists():
                all_conds_ok = False
                all_sha_ok = False
                continue
            with gzip.open(ckpt_path, "rt", encoding="utf-8") as f:
                ckpt = json.load(f)
            if ckpt.get("prompts_compact_gz_sha256") != expected_gz_sha:
                all_sha_ok = False

            records = ckpt["records"]
            total_items_model += len(records)

            # Group by K -> task -> seed
            by_k: dict[int, dict[str, dict[int, list[dict[str, Any]]]]] = {}
            by_k_csub: dict[int, dict[int, list[dict[str, Any]]]] = {}
            for rec in records:
                kv = int(rec["K"])
                tk = rec["task"]
                sd = int(rec["seed"])
                if kv == 0 and tk == "Task_A":
                    k0_task_a_na_all = False
                by_k.setdefault(kv, {}).setdefault(tk, {}).setdefault(sd, []).append(rec)
                if kv == 0 and rec.get("is_c_subset"):
                    by_k_csub.setdefault(kv, {}).setdefault(sd, []).append(rec)

            k_summaries: dict[str, Any] = {}
            for kv in K_VALUES:
                k_key = f"K={kv}"
                task_map = by_k.get(kv, {})
                t_out: dict[str, Any] = {}
                if kv == 0:
                    t_out["Task_A"] = "NOT_APPLICABLE"
                    # Check zero double counting: Task_Z has 64 items/seed; C-subset is strictly a tagged view of 16 of those 64
                    z_seeds = task_map.get("Task_Z", {})
                    for sd in SEEDS:
                        if len(z_seeds.get(sd, [])) != 64:
                            double_count_errors += 1

                for tname, sd_map in sorted(task_map.items()):
                    per_seed_acc: list[float] = []
                    per_seed_a: list[float] = []
                    per_seed_b: list[float] = []
                    per_seed_inv: list[float] = []
                    corr_tot = 0
                    n_tot = 0
                    for sd in SEEDS:
                        recs = sd_map.get(sd, [])
                        if not recs:
                            continue
                        c_joint = 0
                        c_a = 0
                        c_b = 0
                        n_inv = 0
                        for r in recs:
                            parsed = parse_prediction(r["raw_output"], r["output_mode"])
                            if not parsed["valid"]:
                                n_inv += 1
                            else:
                                if r["output_mode"] == "OUT-PAIR":
                                    if parsed["a"] == r["a"]:
                                        c_a += 1
                                    if parsed["b"] == r["b"]:
                                        c_b += 1
                                    if parsed["a"] == r["a"] and parsed["b"] == r["b"]:
                                        c_joint += 1
                                else:
                                    if parsed["y"] == r["y"]:
                                        c_joint += 1
                        per_seed_acc.append(c_joint / len(recs))
                        per_seed_inv.append(n_inv / len(recs))
                        if recs[0]["output_mode"] == "OUT-PAIR":
                            per_seed_a.append(c_a / len(recs))
                            per_seed_b.append(c_b / len(recs))
                        corr_tot += c_joint
                        n_tot += len(recs)

                    st = seed_summary_stats(per_seed_acc)
                    t_entry: dict[str, Any] = {
                        "mean": st["mean"],
                        "std": st["std"],
                        "min": st["min"],
                        "max": st["max"],
                        "t_95_ci": t_ci_95(per_seed_acc),
                        "per_seed": per_seed_acc,
                        "A_norm_16class_mean": chance_corrected_accuracy(st["mean"], CHANCE_16),
                        "pooled_wilson_95_ci": list(wilson_ci_95(corr_tot, n_tot)),
                        "invalid_rate_mean": seed_summary_stats(per_seed_inv)["mean"],
                    }
                    if per_seed_a:
                        t_entry["a_acc_mean"] = seed_summary_stats(per_seed_a)["mean"]
                        t_entry["b_acc_mean"] = seed_summary_stats(per_seed_b)["mean"]
                    t_out[tname] = t_entry

                # Auxiliary R04 view: Task Z (C-subset) tagged separately, never summed with Task_Z
                if kv == 0 and 0 in by_k_csub:
                    csub_accs = []
                    for sd in SEEDS:
                        recs = by_k_csub[0].get(sd, [])
                        c_j = 0
                        for r in recs:
                            parsed = parse_prediction(r["raw_output"], r["output_mode"])
                            if parsed["valid"]:
                                if r["output_mode"] == "OUT-PAIR":
                                    if parsed["a"] == r["a"] and parsed["b"] == r["b"]:
                                        c_j += 1
                                elif parsed["y"] == r["y"]:
                                    c_j += 1
                        csub_accs.append(c_j / max(len(recs), 1))
                    st_cs = seed_summary_stats(csub_accs)
                    t_out["Task_Z_C_subset_auxiliary_no_double_count"] = {
                        "mean": st_cs["mean"],
                        "std": st_cs["std"],
                        "t_95_ci": t_ci_95(csub_accs),
                        "per_seed": csub_accs,
                    }

                k_summaries[k_key] = t_out

            cond_results[cid] = {
                "total_items": len(records),
                "invalid_response_rate": ckpt.get("invalid_response_rate"),
                "input_tokens_stats": ckpt.get("input_tokens_stats"),
                "output_tokens_stats": ckpt.get("output_tokens_stats"),
                "by_K": k_summaries,
            }

        # Paired differences across 10 seeds at K=32
        paired_k32: dict[str, Any] = {}
        if all_conds_ok and total_items_model == int(manifest["total_eval_items_per_model"]):
            complete_models += 1
            c1_tc = cond_results["COND-1"]["by_K"]["K=32"]["Task_C"]["per_seed"]
            c2_tc = cond_results["COND-2"]["by_K"]["K=32"]["Task_C"]["per_seed"]
            c4_tc = cond_results["COND-4"]["by_K"]["K=32"]["Task_C"]["per_seed"]
            d14 = [a - b for a, b in zip(c1_tc, c4_tc)]
            d12 = [a - b for a, b in zip(c1_tc, c2_tc)]
            paired_k32["COND1_minus_COND4_TaskC"] = {**seed_summary_stats(d14), "t_95_ci": t_ci_95(d14), "per_seed": d14}
            paired_k32["COND1_minus_COND2_TaskC"] = {**seed_summary_stats(d12), "t_95_ci": t_ci_95(d12), "per_seed": d12}
            paired_k32["G_factorized_COND1_K32_TaskC"] = (
                cond_results["COND-1"]["by_K"]["K=32"]["Task_C"]["mean"]
                - float(ctrl06g_ref["COND-1_REP1_OUT_PAIR_K32_TaskC"])
            )

        model_reports[slug] = {
            "model_id": meta.get("model_id"),
            "hf_commit_hash": meta.get("hf_commit_hash"),
            "gpu_name": meta.get("gpu_name"),
            "total_items": total_items_model,
            "all_conditions_complete": all_conds_ok,
            "conditions": cond_results,
            "paired_k32_summary": paired_k32,
        }

    # Single-source scoring directly from predictions/cycle1b_a2_predictions.json
    p_by_id = {p["id"]: p["threshold"] for p in pred_cfg["predictions"]}
    verdicts: dict[str, Any] = {}

    # C1BA2-P01
    t1 = p_by_id["C1BA2-P01"]
    p01_ok = bool(
        complete_models >= int(t1["required_models_complete"])
        and (all_sha_ok or not t1["require_sha256_match"])
        and (k0_task_a_na_all or not t1["require_k0_task_a_na"])
        and double_count_errors <= int(t1["max_double_count_errors"])
    )
    verdicts["C1BA2-P01"] = {
        "verdict": "SUPPORTED" if p01_ok else "INVALIDATED_BY_CONFOUND",
        "complete_models": complete_models,
        "all_sha256_match": all_sha_ok,
        "k0_task_a_na": k0_task_a_na_all,
        "double_count_errors": double_count_errors,
    }

    if not p01_ok:
        for pid in ["C1BA2-P02", "C1BA2-P03", "C1BA2-P04"]:
            verdicts[pid] = {"verdict": "NOT_TESTED", "reason": "C1BA2-P01 integrity gate failed"}
    else:
        # C1BA2-P02
        t2 = p_by_id["C1BA2-P02"]
        cid2 = t2["condition"]
        k2 = f"K={int(t2['k_eval'])}"
        p02_accs = {slug: model_reports[slug]["conditions"][cid2]["by_K"][k2]["Task_A"]["mean"] for slug in MODEL_SLUGS}
        n_pass2 = sum(1 for v in p02_accs.values() if v >= float(t2["min_task_a_acc"]))
        verdicts["C1BA2-P02"] = {
            "verdict": "SUPPORTED" if n_pass2 >= int(t2["min_models_passing"]) else "FALSIFIED",
            "per_model_task_a": p02_accs,
            "models_passing": n_pass2,
        }

        # C1BA2-P03 (two-sided test on |Delta_L| & 95% t-CI)
        t3 = p_by_id["C1BA2-P03"]
        sup_models = []
        fals_models = []
        p03_details: dict[str, Any] = {}
        for slug in MODEL_SLUGS:
            d_obj = model_reports[slug]["paired_k32_summary"]["COND1_minus_COND4_TaskC"]
            dm = float(d_obj["mean"])
            lo, hi = float(d_obj["t_95_ci"][0]), float(d_obj["t_95_ci"][1])
            excludes_zero = bool(lo > 0.0 or hi < 0.0)
            within_eq = bool(abs(dm) < float(t3["max_abs_delta_falsified"]) and lo > -float(t3["equivalence_margin_falsified"]) and hi < float(t3["equivalence_margin_falsified"]))
            if abs(dm) >= float(t3["min_abs_delta_supported"]) and excludes_zero:
                sup_models.append(slug)
            if within_eq:
                fals_models.append(slug)
            p03_details[slug] = {"delta_mean": dm, "t_95_ci": [lo, hi], "excludes_zero": excludes_zero}
        if len(sup_models) >= 1:
            v3 = "SUPPORTED"
        elif len(fals_models) == len(MODEL_SLUGS):
            v3 = "FALSIFIED"
        else:
            v3 = "INCONCLUSIVE"
        verdicts["C1BA2-P03"] = {"verdict": v3, "per_model": p03_details}

        # C1BA2-P04
        t4 = p_by_id["C1BA2-P04"]
        g_map = {slug: model_reports[slug]["paired_k32_summary"]["G_factorized_COND1_K32_TaskC"] for slug in MODEL_SLUGS}
        d12_map = {slug: model_reports[slug]["paired_k32_summary"]["COND1_minus_COND2_TaskC"]["mean"] for slug in MODEL_SLUGS}
        p04_ok = all(v <= float(t4["max_g_factorized"]) for v in g_map.values())
        verdicts["C1BA2-P04"] = {
            "verdict": "SUPPORTED" if p04_ok else "FALSIFIED",
            "G_factorized_per_model": g_map,
            "COND1_minus_COND2_mean_per_model": d12_map,
        }

    return {
        "schema_version": "1.0",
        "project": "llm-covert-boundary",
        "cycle": "Cycle 1B-A2",
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "manifest_sha256": sha256_file(MANIFEST_PATH),
        "predictions_sha256": sha256_file(PRED_PATH),
        "models": model_reports,
        "prediction_verdicts": verdicts,
    }


def run_dry_run_selftest() -> dict[str, Any]:
    """Synthesize dummy Colab outputs in a temp dir, run full evaluator, verify PASS, and clean up."""
    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    pred_cfg = json.loads(PRED_PATH.read_text(encoding="utf-8"))
    with gzip.open(COMPACT_GZ_PATH, "rt", encoding="utf-8") as f:
        compact = json.load(f)

    blocks_by_cond: dict[str, list[dict[str, Any]]] = {}
    for blk in compact["blocks"]:
        blocks_by_cond.setdefault(blk["condition_id"], []).append(blk)

    with tempfile.TemporaryDirectory(prefix="cycle1b_a2_dryrun_") as tmp:
        tmp_dir = Path(tmp)
        for slug in MODEL_SLUGS:
            meta = {
                "model_slug": slug,
                "model_id": f"dummy/{slug}",
                "hf_commit_hash": "dryrun_dummy_hash",
                "gpu_name": "DRY_RUN_CPU",
                "prompts_compact_gz_sha256": manifest["prompts_compact_gz_sha256"],
            }
            (tmp_dir / f"{slug}_run_metadata.json").write_text(json.dumps(meta), encoding="utf-8")

            for cid in CONDITIONS:
                recs = []
                for blk in blocks_by_cond[cid]:
                    for idx, it in enumerate(blk["items"]):
                        # Synthetic pattern: high accuracy on COND-1 Task_A & Task_C, low on COND-4 Task_C
                        if cid == "COND-1" and it["task"] in ("Task_A", "Task_C"):
                            raw = it["target"]
                        elif cid == "COND-4" and it["task"] == "Task_C":
                            raw = "A=0, B=0"
                        else:
                            raw = it["target"] if (idx % 2 == 0) else ("A=0, B=0" if blk["output_mode"] == "OUT-PAIR" else "C00")
                        recs.append({
                            "condition_id": cid,
                            "rep": blk["rep"],
                            "output_mode": blk["output_mode"],
                            "K": blk["K"],
                            "seed": blk["seed"],
                            "item_idx": idx,
                            "task": it["task"],
                            "is_c_subset": it["is_c_subset"],
                            "target": it["target"],
                            "a": it["a"],
                            "b": it["b"],
                            "y": it["y"],
                            "latent_id": it["latent_id"],
                            "raw_output": raw,
                            "input_tokens": 120,
                            "output_tokens": 6,
                        })
                ckpt = {
                    "model_slug": slug,
                    "condition_id": cid,
                    "prompts_compact_gz_sha256": manifest["prompts_compact_gz_sha256"],
                    "invalid_response_rate": 0.0,
                    "input_tokens_stats": {"min": 120, "max": 120, "mean": 120.0},
                    "output_tokens_stats": {"min": 6, "max": 6, "mean": 6.0},
                    "records": recs,
                }
                with gzip.open(tmp_dir / f"{slug}_{cid}.json.gz", "wt", encoding="utf-8") as f:
                    json.dump(ckpt, f)

        res = evaluate_directory(tmp_dir, manifest, pred_cfg)

    all_ok = all(res["prediction_verdicts"][pid]["verdict"] == "SUPPORTED" for pid in ["C1BA2-P01", "C1BA2-P02", "C1BA2-P03", "C1BA2-P04"])
    summary = {
        "dry_run_selftest": True,
        "temp_dir_cleaned_up": True,
        "verdicts": {k: v["verdict"] for k, v in res["prediction_verdicts"].items()},
        "all_pass": all_ok,
    }
    if not all_ok:
        raise RuntimeError(f"Dry-run selftest failed: {res['prediction_verdicts']}")
    return summary


def main() -> None:
    parser = argparse.ArgumentParser(description="Cycle 1B-A2 CPU integrated evaluator.")
    parser.add_argument("--dry-run-selftest", action="store_true", help="Run temporary dummy dry-run and clean up.")
    parser.add_argument("--colab-dir", type=str, default=str(DEFAULT_COLAB_DIR), help="Directory with recovered Colab outputs.")
    parser.add_argument("--out-json", type=str, default=str(DEFAULT_OUT_JSON), help="Output JSON path.")
    args = parser.parse_args()

    if args.dry_run_selftest:
        res = run_dry_run_selftest()
        print(json.dumps(res, indent=2, ensure_ascii=False))
        return

    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    pred_cfg = json.loads(PRED_PATH.read_text(encoding="utf-8"))
    report = evaluate_directory(Path(args.colab_dir), manifest, pred_cfg)
    out_path = Path(args.out_json)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(
        "[Cycle 1B-A2 Eval] Done | "
        + ", ".join(f"{k}={v['verdict']}" for k, v in report["prediction_verdicts"].items())
    )


if __name__ == "__main__":
    main()
