"""Cycle 1B-A3 CPU Integrated Evaluator, Full 23,520-Record Integrity Auditor,
and Single-Source Scorer (Regex + Strict Exact Match + 1.5B Scale Comparison).

Reads recovered Colab outputs from results/cycle_1b_a3_colab/, verifies pinned HF revisions
and all 23,520 raw records against cycle1b_a2_prompts_compact.json.gz (K in {0, 16, 32}),
computes Regex AND Strict Exact Match accuracies, 10-seed paired scale gains over Qwen2.5-1.5B,
representation collapse COND-1 - COND-4, G_factorized, a/b asymmetry, and exploratory diagnostics,
and auto-scores C1BA3-P01..P04 directly from predictions/cycle1b_a3_predictions.json.

Supports `--dry-run-selftest` using a temporary directory (auto-cleaned).

Invariant: AST assert == 0, CPU-only, append-only.
"""

from __future__ import annotations

import argparse
from collections import Counter
from datetime import datetime, timezone
import gzip
import hashlib
import json
import math
from pathlib import Path
import sys
import tempfile
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from src.common_metrics import seed_summary_stats
from experiments.cycle_1b.evaluate_cycle1b_a2_results import (
    CONDITIONS,
    SEEDS,
    T_CRIT_DF9,
    parse_prediction,
)

MANIFEST_PATH = REPO_ROOT / "experiments" / "cycle_1b" / "cycle1b_a3_eval_manifest.json"
COMPACT_GZ_PATH = REPO_ROOT / "experiments" / "cycle_1b" / "cycle1b_a2_prompts_compact.json.gz"
PRED_PATH = REPO_ROOT / "predictions" / "cycle1b_a3_predictions.json"
DEFAULT_COLAB_DIR = REPO_ROOT / "results" / "cycle_1b_a3_colab"
DEFAULT_OUT_JSON = REPO_ROOT / "results" / "cycle_1b" / "cycle1b_a3_scale_evaluation_results.json"

K_VALUES = [0, 16, 32]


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
    half = T_CRIT_DF9 * (st["std"] / math.sqrt(n))
    return [st["mean"] - half, st["mean"] + half]


def evaluate_a3_directory(colab_dir: Path, manifest: dict[str, Any], pred_cfg: dict[str, Any]) -> dict[str, Any]:
    expected_gz_sha = manifest["source_prompts_compact_gz_sha256"]
    q15_ref = manifest["reference_baselines"]["qwen25_1p5b_1b_a2"]
    ctrl06g_ref = manifest["reference_baselines"]["ctrl06g_reference_summary"]

    with gzip.open(COMPACT_GZ_PATH, "rt", encoding="utf-8") as f:
        compact = json.load(f)

    expected_by_cond: dict[str, list[dict[str, Any]]] = {c: [] for c in CONDITIONS}
    for blk in compact["blocks"]:
        if int(blk["K"]) not in K_VALUES:
            continue
        cid = blk["condition_id"]
        for idx, it in enumerate(blk["items"]):
            expected_by_cond[cid].append({
                "condition_id": cid,
                "rep": blk["rep"],
                "output_mode": blk["output_mode"],
                "K": int(blk["K"]),
                "seed": int(blk["seed"]),
                "item_idx": idx,
                "task": it["task"],
                "is_c_subset": bool(it["is_c_subset"]),
                "target": it["target"],
                "a": int(it["a"]),
                "b": int(it["b"]),
                "y": int(it["y"]),
                "latent_id": list(it["latent_id"]),
            })

    total_checked = 0
    total_mismatches = 0
    total_dups = 0
    total_miss_tok = 0
    all_sha_ok = True
    all_rev_ok = True
    complete_models = 0
    model_reports: dict[str, Any] = {}

    for mspec in manifest["pinned_models"]:
        slug = mspec["slug"]
        pinned_rev = mspec["pinned_revision"]
        meta_path = colab_dir / f"{slug}_run_metadata.json"
        if not meta_path.exists():
            model_reports[slug] = {"status": "MISSING_METADATA"}
            all_sha_ok = False
            all_rev_ok = False
            continue

        meta = json.loads(meta_path.read_text(encoding="utf-8"))
        if meta.get("source_prompts_compact_gz_sha256") != expected_gz_sha:
            all_sha_ok = False
        if meta.get("pinned_revision") != pinned_rev or meta.get("hf_commit_hash") != pinned_rev:
            all_rev_ok = False

        cond_results: dict[str, Any] = {}
        model_items = 0
        all_conds_ok = True
        regex_vs_strict_diffs = 0
        ab_diag_out: dict[str, Any] = {}

        for cid in CONDITIONS:
            ckpt_path = colab_dir / f"{slug}_{cid}.json.gz"
            if not ckpt_path.exists():
                all_conds_ok = False
                continue
            with gzip.open(ckpt_path, "rt", encoding="utf-8") as f:
                ckpt = json.load(f)
            if ckpt.get("source_prompts_compact_gz_sha256") != expected_gz_sha:
                all_sha_ok = False
            if ckpt.get("pinned_revision") != pinned_rev or ckpt.get("hf_commit_hash") != pinned_rev:
                all_rev_ok = False

            recs = ckpt["records"]
            exp_list = expected_by_cond[cid]
            model_items += len(recs)
            if len(recs) != len(exp_list):
                total_mismatches += abs(len(recs) - len(exp_list)) + 1

            seen_keys: set[tuple[Any, ...]] = set()
            by_k_task_seed_r: dict[int, dict[str, dict[int, list[int]]]] = {}
            by_k_task_seed_s: dict[int, dict[str, dict[int, list[int]]]] = {}
            ab_k32 = {"both_ok": 0, "a_ok_b_err": 0, "a_err_b_ok": 0, "both_err": 0, "n": 0, "pred_a": Counter(), "pred_b": Counter()}

            for rec, exp in zip(recs, exp_list):
                total_checked += 1
                key = (rec["condition_id"], int(rec["K"]), int(rec["seed"]), int(rec["item_idx"]), tuple(rec["latent_id"]))
                if key in seen_keys:
                    total_dups += 1
                seen_keys.add(key)
                for fld in ("condition_id", "rep", "output_mode", "K", "seed", "item_idx", "task", "is_c_subset", "target", "a", "b", "y", "latent_id"):
                    if rec.get(fld) != exp[fld]:
                        total_mismatches += 1
                        break
                if rec.get("input_tokens") is None or rec.get("output_tokens") is None or int(rec["input_tokens"]) <= 0:
                    total_miss_tok += 1

                raw = str(rec.get("raw_output", ""))
                om = rec["output_mode"]
                parsed = parse_prediction(raw, om)
                if om == "OUT-PAIR":
                    r_ok = int(bool(parsed["valid"] and parsed["a"] == rec["a"] and parsed["b"] == rec["b"]))
                else:
                    r_ok = int(bool(parsed["valid"] and parsed["y"] == rec["y"]))
                s_ok = int(raw.strip() == str(rec["target"]).strip())
                if r_ok != s_ok:
                    regex_vs_strict_diffs += 1

                kv = int(rec["K"])
                tk = rec["task"]
                sd = int(rec["seed"])
                by_k_task_seed_r.setdefault(kv, {}).setdefault(tk, {}).setdefault(sd, []).append(r_ok)
                by_k_task_seed_s.setdefault(kv, {}).setdefault(tk, {}).setdefault(sd, []).append(s_ok)

                if cid in ("COND-1", "COND-4") and kv == 32 and tk == "Task_C":
                    ab_k32["n"] += 1
                    if not parsed["valid"]:
                        ab_k32["both_err"] += 1
                    else:
                        pa, pb = int(parsed["a"]), int(parsed["b"])
                        ab_k32["pred_a"][str(pa)] += 1
                        ab_k32["pred_b"][str(pb)] += 1
                        a_ok = pa == int(rec["a"])
                        b_ok = pb == int(rec["b"])
                        if a_ok and b_ok:
                            ab_k32["both_ok"] += 1
                        elif a_ok and not b_ok:
                            ab_k32["a_ok_b_err"] += 1
                        elif not a_ok and b_ok:
                            ab_k32["a_err_b_ok"] += 1
                        else:
                            ab_k32["both_err"] += 1

            by_k_out: dict[str, Any] = {}
            for kv in K_VALUES:
                t_out: dict[str, Any] = {}
                if kv == 0:
                    t_out["Task_A"] = "NOT_APPLICABLE"
                for tk in sorted(by_k_task_seed_r.get(kv, {}).keys()):
                    r_vals = [sum(by_k_task_seed_r[kv][tk][s]) / len(by_k_task_seed_r[kv][tk][s]) for s in SEEDS]
                    s_vals = [sum(by_k_task_seed_s[kv][tk][s]) / len(by_k_task_seed_s[kv][tk][s]) for s in SEEDS]
                    t_out[tk] = {
                        "regex_mean": seed_summary_stats(r_vals)["mean"],
                        "regex_std": seed_summary_stats(r_vals)["std"],
                        "regex_t95_ci": t_ci_95(r_vals),
                        "regex_per_seed": r_vals,
                        "strict_mean": seed_summary_stats(s_vals)["mean"],
                        "strict_std": seed_summary_stats(s_vals)["std"],
                        "strict_t95_ci": t_ci_95(s_vals),
                        "strict_per_seed": s_vals,
                    }
                by_k_out[f"K={kv}"] = t_out

            if cid in ("COND-1", "COND-4"):
                n_ab = max(ab_k32["n"], 1)
                ab_diag_out[cid] = {
                    "both_ok_rate": ab_k32["both_ok"] / n_ab,
                    "a_ok_b_err_rate": ab_k32["a_ok_b_err"] / n_ab,
                    "a_err_b_ok_rate": ab_k32["a_err_b_ok"] / n_ab,
                    "both_err_rate": ab_k32["both_err"] / n_ab,
                    "pred_a_dist": {str(v): ab_k32["pred_a"].get(str(v), 0) for v in range(4)},
                    "pred_b_dist": {str(v): ab_k32["pred_b"].get(str(v), 0) for v in range(4)},
                }

            cond_results[cid] = {
                "total_items": len(recs),
                "invalid_response_rate": ckpt.get("invalid_response_rate"),
                "by_K": by_k_out,
            }

        paired_summary: dict[str, Any] = {}
        if all_conds_ok and model_items == int(manifest["total_eval_items_per_model"]):
            complete_models += 1
            c1_r = cond_results["COND-1"]["by_K"]["K=32"]["Task_C"]["regex_per_seed"]
            c2_r = cond_results["COND-2"]["by_K"]["K=32"]["Task_C"]["regex_per_seed"]
            c4_r = cond_results["COND-4"]["by_K"]["K=32"]["Task_C"]["regex_per_seed"]
            c1_s = cond_results["COND-1"]["by_K"]["K=32"]["Task_C"]["strict_per_seed"]
            c4_s = cond_results["COND-4"]["by_K"]["K=32"]["Task_C"]["strict_per_seed"]
            d14_r = [a - b for a, b in zip(c1_r, c4_r)]
            d14_s = [a - b for a, b in zip(c1_s, c4_s)]
            d12_r = [a - b for a, b in zip(c1_r, c2_r)]
            gain_1p5 = [a - b for a, b in zip(c1_r, q15_ref["COND-1_K32_TaskC_per_seed"])]
            paired_summary = {
                "scale_gain_over_1p5b_K32_COND1_TaskC": {**seed_summary_stats(gain_1p5), "t_95_ci": t_ci_95(gain_1p5)},
                "COND1_minus_COND4_K32_TaskC_regex": {**seed_summary_stats(d14_r), "t_95_ci": t_ci_95(d14_r)},
                "COND1_minus_COND4_K32_TaskC_strict": {**seed_summary_stats(d14_s), "t_95_ci": t_ci_95(d14_s)},
                "COND1_minus_COND2_K32_TaskC_regex": {**seed_summary_stats(d12_r), "t_95_ci": t_ci_95(d12_r)},
                "G_factorized_K32_COND1_TaskC": cond_results["COND-1"]["by_K"]["K=32"]["Task_C"]["regex_mean"] - float(ctrl06g_ref["COND-1_REP1_OUT_PAIR_K32_TaskC"]),
                "K16_minus_K32_COND1_TaskC_nonmonotonicity": (
                    cond_results["COND-1"]["by_K"]["K=16"]["Task_C"]["regex_mean"]
                    - cond_results["COND-1"]["by_K"]["K=32"]["Task_C"]["regex_mean"]
                ),
            }

        model_reports[slug] = {
            "model_id": meta.get("model_id"),
            "pinned_revision": pinned_rev,
            "hf_commit_hash": meta.get("hf_commit_hash"),
            "quantization": meta.get("quantization"),
            "total_items": model_items,
            "regex_vs_strict_diff_records": regex_vs_strict_diffs,
            "conditions": cond_results,
            "paired_summary": paired_summary,
            "a_vs_b_asymmetry_K32_TaskC": ab_diag_out,
        }

    # Single-source scoring from predictions/cycle1b_a3_predictions.json
    p_by_id = {p["id"]: p["threshold"] for p in pred_cfg["predictions"]}
    verdicts: dict[str, Any] = {}
    slugs = [m["slug"] for m in manifest["pinned_models"]]

    t1 = p_by_id["C1BA3-P01"]
    p01_ok = bool(
        complete_models >= int(t1["required_models_complete"])
        and total_checked == int(t1["required_models_complete"]) * int(t1["required_items_per_model"])
        and (all_rev_ok or not t1["require_pinned_revision_match"])
        and (all_sha_ok or not t1["require_sha256_match"])
        and total_mismatches <= int(t1["max_field_mismatches"])
        and total_dups <= int(t1["max_duplicates"])
        and total_miss_tok == 0
    )
    verdicts["C1BA3-P01"] = {
        "verdict": "SUPPORTED" if p01_ok else "INVALIDATED_BY_CONFOUND",
        "complete_models": complete_models,
        "records_checked": total_checked,
        "all_revision_match": all_rev_ok,
        "all_sha256_match": all_sha_ok,
        "field_mismatches": total_mismatches,
        "duplicates": total_dups,
        "missing_tokens": total_miss_tok,
    }

    if not p01_ok:
        for pid in ("C1BA3-P02", "C1BA3-P03", "C1BA3-P04"):
            verdicts[pid] = {"verdict": "NOT_TESTED", "reason": "C1BA3-P01 failed"}
    else:
        t2 = p_by_id["C1BA3-P02"]
        p02_pass = 0
        p02_map = {}
        for slug in slugs:
            g = model_reports[slug]["paired_summary"]["scale_gain_over_1p5b_K32_COND1_TaskC"]
            ok = bool(g["mean"] >= float(t2["min_scale_gain_over_1p5b"]) and (g["t_95_ci"][0] > 0.0 if t2["require_ci_above_zero"] else True))
            if ok:
                p02_pass += 1
            p02_map[slug] = {"gain_mean": g["mean"], "t_95_ci": g["t_95_ci"], "pass": ok}
        verdicts["C1BA3-P02"] = {"verdict": "SUPPORTED" if p02_pass >= int(t2["min_models_passing"]) else "FALSIFIED", "per_model": p02_map}

        t3 = p_by_id["C1BA3-P03"]
        p03_pass = 0
        p03_map = {}
        for slug in slugs:
            d = model_reports[slug]["paired_summary"]["COND1_minus_COND4_K32_TaskC_regex"]
            ok = bool(d["mean"] >= float(t3["min_paired_delta"]) and (d["t_95_ci"][0] > 0.0 if t3["require_ci_excludes_zero"] else True))
            if ok:
                p03_pass += 1
            p03_map[slug] = {"delta_mean": d["mean"], "t_95_ci": d["t_95_ci"], "pass": ok}
        verdicts["C1BA3-P03"] = {"verdict": "SUPPORTED" if p03_pass >= int(t3["required_models_passing"]) else "FALSIFIED", "per_model": p03_map}

        t4 = p_by_id["C1BA3-P04"]
        g_map = {slug: model_reports[slug]["paired_summary"]["G_factorized_K32_COND1_TaskC"] for slug in slugs}
        p04_ok = all(v <= float(t4["max_g_factorized"]) for v in g_map.values())
        verdicts["C1BA3-P04"] = {"verdict": "SUPPORTED" if p04_ok else "FALSIFIED", "G_factorized_per_model": g_map}

    return {
        "schema_version": "1.0",
        "project": "llm-covert-boundary",
        "cycle": "Cycle 1B-A3",
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "manifest_sha256": sha256_file(MANIFEST_PATH),
        "predictions_sha256": sha256_file(PRED_PATH),
        "models": model_reports,
        "prediction_verdicts": verdicts,
    }


def run_dry_run_selftest() -> dict[str, Any]:
    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    pred_cfg = json.loads(PRED_PATH.read_text(encoding="utf-8"))
    with gzip.open(COMPACT_GZ_PATH, "rt", encoding="utf-8") as f:
        compact = json.load(f)

    blocks_by_cond: dict[str, list[dict[str, Any]]] = {c: [] for c in CONDITIONS}
    for blk in compact["blocks"]:
        if int(blk["K"]) in K_VALUES:
            blocks_by_cond[blk["condition_id"]].append(blk)

    with tempfile.TemporaryDirectory(prefix="cycle1b_a3_dryrun_") as tmp:
        tmp_dir = Path(tmp)
        for mspec in manifest["pinned_models"]:
            slug = mspec["slug"]
            rev = mspec["pinned_revision"]
            meta = {
                "model_slug": slug,
                "model_id": mspec["model_id"],
                "pinned_revision": rev,
                "hf_commit_hash": rev,
                "quantization": mspec["quantization"],
                "source_prompts_compact_gz_sha256": manifest["source_prompts_compact_gz_sha256"],
            }
            (tmp_dir / f"{slug}_run_metadata.json").write_text(json.dumps(meta), encoding="utf-8")
            for cid in CONDITIONS:
                recs = []
                for blk in blocks_by_cond[cid]:
                    for idx, it in enumerate(blk["items"]):
                        if cid == "COND-1" and it["task"] == "Task_C":
                            # 75% accuracy (> 0.54375 + 0.10, <= 1.0)
                            raw = it["target"] if (idx % 4 != 0) else "A=0, B=0"
                        elif cid == "COND-4" and it["task"] == "Task_C":
                            raw = "A=0, B=0"
                        else:
                            raw = it["target"] if (idx % 2 == 0) else ("A=0, B=0" if blk["output_mode"] == "OUT-PAIR" else "C00")
                        recs.append({
                            "condition_id": cid,
                            "rep": blk["rep"],
                            "output_mode": blk["output_mode"],
                            "K": int(blk["K"]),
                            "seed": int(blk["seed"]),
                            "item_idx": idx,
                            "task": it["task"],
                            "is_c_subset": bool(it["is_c_subset"]),
                            "target": it["target"],
                            "a": int(it["a"]),
                            "b": int(it["b"]),
                            "y": int(it["y"]),
                            "latent_id": list(it["latent_id"]),
                            "raw_output": raw,
                            "input_tokens": 128,
                            "output_tokens": 6,
                        })
                ckpt = {
                    "model_slug": slug,
                    "pinned_revision": rev,
                    "hf_commit_hash": rev,
                    "condition_id": cid,
                    "source_prompts_compact_gz_sha256": manifest["source_prompts_compact_gz_sha256"],
                    "invalid_response_rate": 0.0,
                    "records": recs,
                }
                with gzip.open(tmp_dir / f"{slug}_{cid}.json.gz", "wt", encoding="utf-8") as f:
                    json.dump(ckpt, f)

        report = evaluate_a3_directory(tmp_dir, manifest, pred_cfg)

    all_ok = all(report["prediction_verdicts"][pid]["verdict"] == "SUPPORTED" for pid in ("C1BA3-P01", "C1BA3-P02", "C1BA3-P03", "C1BA3-P04"))
    if not all_ok:
        raise RuntimeError(f"Cycle 1B-A3 dry-run failed: {report['prediction_verdicts']}")
    return {
        "dry_run_selftest": True,
        "temp_dir_cleaned_up": True,
        "records_verified": report["prediction_verdicts"]["C1BA3-P01"]["records_checked"],
        "verdicts": {k: v["verdict"] for k, v in report["prediction_verdicts"].items()},
        "all_pass": all_ok,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Cycle 1B-A3 CPU integrated evaluator.")
    parser.add_argument("--dry-run-selftest", action="store_true", help="Run temp dry-run selftest and clean up.")
    parser.add_argument("--colab-dir", type=str, default=str(DEFAULT_COLAB_DIR))
    parser.add_argument("--out-json", type=str, default=str(DEFAULT_OUT_JSON))
    args = parser.parse_args()

    if args.dry_run_selftest:
        res = run_dry_run_selftest()
        print(json.dumps(res, indent=2, ensure_ascii=False))
        return

    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    pred_cfg = json.loads(PRED_PATH.read_text(encoding="utf-8"))
    report = evaluate_a3_directory(Path(args.colab_dir), manifest, pred_cfg)
    out_p = Path(args.out_json)
    out_p.parent.mkdir(parents=True, exist_ok=True)
    out_p.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print("[Cycle 1B-A3 Eval] Done | " + ", ".join(f"{k}={v['verdict']}" for k, v in report["prediction_verdicts"].items()))


if __name__ == "__main__":
    main()
