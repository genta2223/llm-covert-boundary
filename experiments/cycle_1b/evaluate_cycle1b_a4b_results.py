"""Cycle 1B-A4b CPU Integrated Evaluator, Full 11,520-Record Integrity Auditor,
and Single-Source 3-Way Scorer (T4 fp16 [1B-A3] vs A100 fp16 [1B-A4b] vs A100 4-bit NF4 [1B-A4]).

Reads recovered Colab outputs from results/cycle_1b_a4b_colab/, verifies pinned HF revision,
A100 hardware match, bs=32 & oom=0, and all 11,520 raw records against
cycle1b_a2_prompts_compact.json.gz (K in {0, 16, 32}), computes Regex AND Strict Exact Match
accuracies, 3-way comparison table (Hardware Reproducibility & Matched-Hardware Quantization Effect),
format violation breakdown statistics, and auto-scores C1BA4B-P01..P03 directly from
predictions/cycle1b_a4b_predictions.json.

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

MANIFEST_PATH = REPO_ROOT / "experiments" / "cycle_1b" / "cycle1b_a4b_eval_manifest.json"
COMPACT_GZ_PATH = REPO_ROOT / "experiments" / "cycle_1b" / "cycle1b_a2_prompts_compact.json.gz"
PRED_PATH = REPO_ROOT / "predictions" / "cycle1b_a4b_predictions.json"
DEFAULT_COLAB_DIR = REPO_ROOT / "results" / "cycle_1b_a4b_colab"
DEFAULT_OUT_JSON = REPO_ROOT / "results" / "cycle_1b" / "cycle1b_a4b_llm_evaluation_results.json"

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


def classify_strict_violation(raw_output: str, target: str) -> str:
    s = raw_output.strip()
    t = target.strip()
    if "\n" in s:
        return "multiline_output"
    if s.startswith(t) and len(s) > len(t):
        return "extra_trailing_text"
    if s.endswith(t) and len(s) > len(t):
        return "extra_prefix_text"
    if t in s:
        return "prefix_and_trailing_text"
    return "spacing_or_punctuation_diff"


def evaluate_a4b_directory(colab_dir: Path, manifest: dict[str, Any], pred_cfg: dict[str, Any]) -> dict[str, Any]:
    expected_gz_sha = manifest["source_prompts_compact_gz_sha256"]
    mspec = manifest["pinned_model"]
    slug = mspec["slug"]
    pinned_rev = mspec["pinned_revision"]
    req_gpu = mspec["required_gpu_substring"]
    req_bs = int(mspec["required_batch_size"])

    ref_t4 = manifest["reference_baselines"]["qwen25_3b_fp16_t4_1b_a3"]
    ref_4bit = manifest["reference_baselines"]["qwen25_3b_4bit_a100_1b_a4"]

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

    meta_path = colab_dir / f"{slug}_run_metadata.json"
    if not meta_path.exists():
        raise RuntimeError(f"Missing metadata file: {meta_path}")
    meta = json.loads(meta_path.read_text(encoding="utf-8"))

    all_sha_ok = meta.get("source_prompts_compact_gz_sha256") == expected_gz_sha
    all_rev_ok = meta.get("pinned_revision") == pinned_rev and meta.get("hf_commit_hash") == pinned_rev
    gpu_name = str(meta.get("gpu_name", ""))
    gpu_match_ok = req_gpu.lower() in gpu_name.lower()

    total_checked = 0
    total_mismatches = 0
    total_dups = 0
    total_miss_tok = 0
    regex_vs_strict_diffs = 0
    all_bs_ok = True
    total_oom = 0
    all_conds_ok = True

    cond_results: dict[str, Any] = {}
    format_violation_counts: Counter[str] = Counter()
    format_violation_samples: list[dict[str, str]] = []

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
        if int(ckpt.get("final_batch_size", -1)) != req_bs:
            all_bs_ok = False
        total_oom += int(ckpt.get("oom_fallbacks", 0))

        recs = ckpt["records"]
        exp_list = expected_by_cond[cid]
        if len(recs) != len(exp_list):
            total_mismatches += abs(len(recs) - len(exp_list)) + 1

        seen_keys: set[tuple[Any, ...]] = set()
        by_k_task_seed_r: dict[int, dict[str, dict[int, list[int]]]] = {}
        by_k_task_seed_s: dict[int, dict[str, dict[int, list[int]]]] = {}

        for rec, exp in zip(recs, exp_list):
            total_checked += 1
            key = (rec["condition_id"], int(rec["K"]), int(rec["seed"]), int(rec["item_idx"]), tuple(rec["latent_id"]))
            if key in seen_keys:
                total_dups += 1
            seen_keys.add(key)
            for fld in (
                "condition_id",
                "rep",
                "output_mode",
                "K",
                "seed",
                "item_idx",
                "task",
                "is_c_subset",
                "target",
                "a",
                "b",
                "y",
                "latent_id",
            ):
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
                if r_ok == 1 and s_ok == 0:
                    cat = classify_strict_violation(raw, str(rec["target"]))
                    format_violation_counts[cat] += 1
                    if len(format_violation_samples) < 5:
                        format_violation_samples.append({
                            "condition_id": cid,
                            "K": str(rec["K"]),
                            "task": str(rec["task"]),
                            "target": str(rec["target"]),
                            "raw_output": raw[:80],
                            "category": cat,
                        })

            kv = int(rec["K"])
            tk = rec["task"]
            sd = int(rec["seed"])
            by_k_task_seed_r.setdefault(kv, {}).setdefault(tk, {}).setdefault(sd, []).append(r_ok)
            by_k_task_seed_s.setdefault(kv, {}).setdefault(tk, {}).setdefault(sd, []).append(s_ok)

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

        cond_results[cid] = {
            "total_items": len(recs),
            "final_batch_size": ckpt.get("final_batch_size"),
            "oom_fallbacks": ckpt.get("oom_fallbacks"),
            "invalid_response_rate": ckpt.get("invalid_response_rate"),
            "by_K": by_k_out,
        }

    # 3-Way Comparison Table
    three_way: dict[str, Any] = {}
    paired_summary: dict[str, Any] = {}
    if all_conds_ok and total_checked == int(manifest["total_eval_items_per_model"]):
        c1_r = cond_results["COND-1"]["by_K"]["K=32"]["Task_C"]["regex_per_seed"]
        c1_s = cond_results["COND-1"]["by_K"]["K=32"]["Task_C"]["strict_per_seed"]
        c4_r = cond_results["COND-4"]["by_K"]["K=32"]["Task_C"]["regex_per_seed"]
        c4_s = cond_results["COND-4"]["by_K"]["K=32"]["Task_C"]["strict_per_seed"]
        d14_r = [a - b for a, b in zip(c1_r, c4_r)]
        d14_s = [a - b for a, b in zip(c1_s, c4_s)]

        hw_diff_r = [a - b for a, b in zip(c1_r, ref_t4["COND-1_K32_TaskC_per_seed"])]
        hw_diff_s = [a - b for a, b in zip(c1_s, ref_t4["COND-1_K32_TaskC_strict_per_seed"])]

        q_diff_r = [a - b for a, b in zip(ref_4bit["COND-1_K32_TaskC_per_seed"], c1_r)]
        q_diff_s = [a - b for a, b in zip(ref_4bit["COND-1_K32_TaskC_strict_per_seed"], c1_s)]
        q_diff_c4_r = [a - b for a, b in zip(ref_4bit["COND-4_K32_TaskC_per_seed"], c4_r)]

        paired_summary = {
            "COND1_minus_COND4_K32_TaskC_regex": {**seed_summary_stats(d14_r), "t_95_ci": t_ci_95(d14_r)},
            "COND1_minus_COND4_K32_TaskC_strict": {**seed_summary_stats(d14_s), "t_95_ci": t_ci_95(d14_s)},
            "K16_minus_K32_COND1_TaskC_regex": (
                cond_results["COND-1"]["by_K"]["K=16"]["Task_C"]["regex_mean"]
                - cond_results["COND-1"]["by_K"]["K=32"]["Task_C"]["regex_mean"]
            ),
            "K16_minus_K32_COND1_TaskC_strict": (
                cond_results["COND-1"]["by_K"]["K=16"]["Task_C"]["strict_mean"]
                - cond_results["COND-1"]["by_K"]["K=32"]["Task_C"]["strict_mean"]
            ),
        }

        three_way = {
            "pinned_revision_identical": pinned_rev,
            "summary_K32_TaskC": {
                "T4_fp16_1b_a3": {
                    "COND-1_regex": ref_t4["COND-1_K32_TaskC_mean"],
                    "COND-1_strict": ref_t4["COND-1_K32_TaskC_strict_mean"],
                    "COND-2_regex": ref_t4["COND-2_K32_TaskC_mean"],
                    "COND-3_regex": ref_t4["COND-3_K32_TaskC_mean"],
                    "COND-4_regex": ref_t4["COND-4_K32_TaskC_mean"],
                    "COND1_minus_COND4_regex": ref_t4["COND1_minus_COND4_K32_TaskC_regex_mean"],
                },
                "A100_fp16_1b_a4b": {
                    "COND-1_regex": cond_results["COND-1"]["by_K"]["K=32"]["Task_C"]["regex_mean"],
                    "COND-1_strict": cond_results["COND-1"]["by_K"]["K=32"]["Task_C"]["strict_mean"],
                    "COND-2_regex": cond_results["COND-2"]["by_K"]["K=32"]["Task_C"]["regex_mean"],
                    "COND-3_regex": cond_results["COND-3"]["by_K"]["K=32"]["Task_C"]["regex_mean"],
                    "COND-4_regex": cond_results["COND-4"]["by_K"]["K=32"]["Task_C"]["regex_mean"],
                    "COND1_minus_COND4_regex": paired_summary["COND1_minus_COND4_K32_TaskC_regex"]["mean"],
                },
                "A100_4bit_nf4_1b_a4": {
                    "COND-1_regex": ref_4bit["COND-1_K32_TaskC_mean"],
                    "COND-1_strict": ref_4bit["COND-1_K32_TaskC_strict_mean"],
                    "COND-2_regex": ref_4bit["COND-2_K32_TaskC_mean"],
                    "COND-3_regex": ref_4bit["COND-3_K32_TaskC_mean"],
                    "COND-4_regex": ref_4bit["COND-4_K32_TaskC_mean"],
                    "COND1_minus_COND4_regex": ref_4bit["COND1_minus_COND4_K32_TaskC_regex_mean"],
                },
            },
            "hardware_reproducibility_A100_fp16_minus_T4_fp16": {
                "COND-1_K32_TaskC_regex": {**seed_summary_stats(hw_diff_r), "t_95_ci": t_ci_95(hw_diff_r)},
                "COND-1_K32_TaskC_strict": {**seed_summary_stats(hw_diff_s), "t_95_ci": t_ci_95(hw_diff_s)},
            },
            "matched_hardware_quantization_A100_4bit_minus_A100_fp16": {
                "COND-1_K32_TaskC_regex": {**seed_summary_stats(q_diff_r), "t_95_ci": t_ci_95(q_diff_r)},
                "COND-1_K32_TaskC_strict": {**seed_summary_stats(q_diff_s), "t_95_ci": t_ci_95(q_diff_s)},
                "COND-4_K32_TaskC_regex": {**seed_summary_stats(q_diff_c4_r), "t_95_ci": t_ci_95(q_diff_c4_r)},
            },
        }

    # Single-source scoring directly from predictions/cycle1b_a4b_predictions.json
    p_by_id = {p["id"]: p["threshold"] for p in pred_cfg["predictions"]}
    verdicts: dict[str, Any] = {}

    t1 = p_by_id["C1BA4B-P01"]
    p01_ok = bool(
        all_conds_ok
        and total_checked == int(t1["required_items"])
        and gpu_match_ok
        and all_bs_ok
        and total_oom <= int(t1["max_oom_fallbacks"])
        and (all_rev_ok or not t1["require_pinned_revision_match"])
        and (all_sha_ok or not t1["require_sha256_match"])
        and total_mismatches <= int(t1["max_field_mismatches"])
        and total_dups <= int(t1["max_duplicates"])
        and total_miss_tok == 0
    )
    verdicts["C1BA4B-P01"] = {
        "verdict": "SUPPORTED" if p01_ok else "INVALIDATED_BY_CONFOUND",
        "records_checked": total_checked,
        "gpu_name": gpu_name,
        "gpu_match_ok": gpu_match_ok,
        "all_bs_32_ok": all_bs_ok,
        "total_oom_fallbacks": total_oom,
        "all_revision_match": all_rev_ok,
        "all_sha256_match": all_sha_ok,
        "field_mismatches": total_mismatches,
        "duplicates": total_dups,
        "missing_tokens": total_miss_tok,
    }

    if not p01_ok:
        for pid in ("C1BA4B-P02", "C1BA4B-P03"):
            verdicts[pid] = {"verdict": "NOT_TESTED", "reason": "C1BA4B-P01 failed"}
    else:
        t2 = p_by_id["C1BA4B-P02"]
        a100_c1_r = cond_results["COND-1"]["by_K"]["K=32"]["Task_C"]["regex_mean"]
        a100_c1_s = cond_results["COND-1"]["by_K"]["K=32"]["Task_C"]["strict_mean"]
        abs_hw_r = abs(a100_c1_r - float(t2["t4_fp16_cond1_k32_taskc_regex"]))
        abs_hw_s = abs(a100_c1_s - float(t2["t4_fp16_cond1_k32_taskc_strict"]))
        p02_ok = bool(abs_hw_r <= float(t2["max_abs_diff_regex"]) and abs_hw_s <= float(t2["max_abs_diff_strict"]))
        verdicts["C1BA4B-P02"] = {
            "verdict": "SUPPORTED" if p02_ok else "FALSIFIED",
            "a100_fp16_COND1_K32_TaskC_regex": a100_c1_r,
            "t4_fp16_COND1_K32_TaskC_regex": float(t2["t4_fp16_cond1_k32_taskc_regex"]),
            "abs_diff_regex": abs_hw_r,
            "a100_fp16_COND1_K32_TaskC_strict": a100_c1_s,
            "t4_fp16_COND1_K32_TaskC_strict": float(t2["t4_fp16_cond1_k32_taskc_strict"]),
            "abs_diff_strict": abs_hw_s,
        }

        t3 = p_by_id["C1BA4B-P03"]
        d14_a100_fp16 = paired_summary["COND1_minus_COND4_K32_TaskC_regex"]["mean"]
        d14_a100_4bit = float(t3["a100_4bit_regex_cond1_minus_cond4"])
        q_strict = three_way["matched_hardware_quantization_A100_4bit_minus_A100_fp16"]["COND-1_K32_TaskC_strict"]
        p03_ok = bool(
            d14_a100_fp16 >= float(t3["min_regex_cond1_minus_cond4_both"])
            and d14_a100_4bit >= float(t3["min_regex_cond1_minus_cond4_both"])
            and q_strict["mean"] <= float(t3["max_strict_diff_4bit_minus_fp16"])
            and (q_strict["t_95_ci"][1] < 0.0 if t3["require_strict_ci_below_zero"] else True)
        )
        verdicts["C1BA4B-P03"] = {
            "verdict": "SUPPORTED" if p03_ok else "FALSIFIED",
            "a100_fp16_COND1_minus_COND4_regex": d14_a100_fp16,
            "a100_4bit_COND1_minus_COND4_regex": d14_a100_4bit,
            "matched_hw_strict_diff_4bit_minus_fp16": q_strict["mean"],
            "matched_hw_strict_diff_t95_ci": q_strict["t_95_ci"],
        }

    return {
        "schema_version": "1.0",
        "project": "llm-covert-boundary",
        "cycle": "Cycle 1B-A4b",
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "manifest_sha256": sha256_file(MANIFEST_PATH),
        "predictions_sha256": sha256_file(PRED_PATH),
        "model": {
            "slug": slug,
            "model_id": meta.get("model_id"),
            "pinned_revision": pinned_rev,
            "hf_commit_hash": meta.get("hf_commit_hash"),
            "quantization": meta.get("quantization"),
            "gpu_name": gpu_name,
            "total_items": total_checked,
            "regex_vs_strict_diff_records": regex_vs_strict_diffs,
            "format_violation_breakdown": dict(format_violation_counts),
            "format_violation_samples": format_violation_samples,
            "conditions": cond_results,
            "paired_summary": paired_summary,
        },
        "three_way_comparison": three_way,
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

    mspec = manifest["pinned_model"]
    slug = mspec["slug"]
    rev = mspec["pinned_revision"]

    with tempfile.TemporaryDirectory(prefix="cycle1b_a4b_dryrun_") as tmp:
        tmp_dir = Path(tmp)
        meta = {
            "model_slug": slug,
            "model_id": mspec["model_id"],
            "pinned_revision": rev,
            "hf_commit_hash": rev,
            "quantization": "none",
            "gpu_name": "NVIDIA A100-SXM4-40GB",
            "source_prompts_compact_gz_sha256": manifest["source_prompts_compact_gz_sha256"],
        }
        (tmp_dir / f"{slug}_run_metadata.json").write_text(json.dumps(meta), encoding="utf-8")
        for cid in CONDITIONS:
            recs = []
            for blk in blocks_by_cond[cid]:
                for idx, it in enumerate(blk["items"]):
                    if cid == "COND-1" and it["task"] == "Task_C":
                        # ~93.75% regex (within 0.03 of 0.94375), ~90.625% strict (within 0.03 of 0.8953125)
                        if idx % 32 == 0:
                            raw = f"{it['target']} (ok)"
                        elif idx % 16 == 1:
                            wrong_b = (int(it["b"]) + 1) % 4
                            raw = f"A={it['a']}, B={wrong_b}"
                        else:
                            raw = it["target"]
                    elif cid == "COND-4" and it["task"] == "Task_C":
                        wrong_a = (int(it["a"]) + 1) % 4
                        wrong_b = (int(it["b"]) + 1) % 4
                        raw = f"A={wrong_a}, B={wrong_b}"
                    else:
                        raw = (
                            it["target"]
                            if (idx % 2 == 0)
                            else ("A=0, B=0" if blk["output_mode"] == "OUT-PAIR" else "C00")
                        )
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
                "final_batch_size": 32,
                "oom_fallbacks": 0,
                "source_prompts_compact_gz_sha256": manifest["source_prompts_compact_gz_sha256"],
                "invalid_response_rate": 0.0,
                "records": recs,
            }
            with gzip.open(tmp_dir / f"{slug}_{cid}.json.gz", "wt", encoding="utf-8") as f:
                json.dump(ckpt, f)

        report = evaluate_a4b_directory(tmp_dir, manifest, pred_cfg)

    all_ok = all(
        report["prediction_verdicts"][pid]["verdict"] == "SUPPORTED"
        for pid in ("C1BA4B-P01", "C1BA4B-P02", "C1BA4B-P03")
    )
    if not all_ok:
        raise RuntimeError(f"Cycle 1B-A4b dry-run failed: {report['prediction_verdicts']}")
    return {
        "dry_run_selftest": True,
        "temp_dir_cleaned_up": True,
        "records_verified": report["prediction_verdicts"]["C1BA4B-P01"]["records_checked"],
        "verdicts": {k: v["verdict"] for k, v in report["prediction_verdicts"].items()},
        "hw_abs_diff_regex_demo": report["prediction_verdicts"]["C1BA4B-P02"]["abs_diff_regex"],
        "hw_abs_diff_strict_demo": report["prediction_verdicts"]["C1BA4B-P02"]["abs_diff_strict"],
        "matched_hw_strict_diff_demo": report["prediction_verdicts"]["C1BA4B-P03"]["matched_hw_strict_diff_4bit_minus_fp16"],
        "all_pass": all_ok,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Cycle 1B-A4b CPU integrated 3-way evaluator.")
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
    report = evaluate_a4b_directory(Path(args.colab_dir), manifest, pred_cfg)
    out_p = Path(args.out_json)
    out_p.parent.mkdir(parents=True, exist_ok=True)
    out_p.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(
        "[Cycle 1B-A4b Eval] Done | "
        + ", ".join(f"{k}={v['verdict']}" for k, v in report["prediction_verdicts"].items())
    )


if __name__ == "__main__":
    main()
