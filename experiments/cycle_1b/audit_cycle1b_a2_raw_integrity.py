"""Cycle 1B-A2 Full 31,360-Record Raw Integrity Audit, Strict Exact Match Sensitivity,
and Attribute a vs b Asymmetry Diagnostic (R01, R04, R07).

Invariant: AST assert == 0, CPU-only, append-only.
"""

from __future__ import annotations

from collections import Counter
from datetime import datetime, timezone
import gzip
import hashlib
import json
import math
from pathlib import Path
import sys
import time
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from src.common_metrics import seed_summary_stats
from experiments.cycle_1b.evaluate_cycle1b_a2_results import (
    CONDITIONS,
    MODEL_SLUGS,
    SEEDS,
    T_CRIT_DF9,
    parse_prediction,
)

MANIFEST_PATH = REPO_ROOT / "experiments" / "cycle_1b" / "cycle1b_a2_eval_manifest.json"
COMPACT_GZ_PATH = REPO_ROOT / "experiments" / "cycle_1b" / "cycle1b_a2_prompts_compact.json.gz"
COLAB_DIR = REPO_ROOT / "results" / "cycle_1b_a2_colab"
OUT_PATH = REPO_ROOT / "results" / "cycle_1b" / "cycle1b_a2_raw_integrity_and_sensitivity.json"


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


def main() -> None:
    t0 = time.perf_counter()
    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    manifest_sha = sha256_file(MANIFEST_PATH)
    gz_sha = sha256_file(COMPACT_GZ_PATH)
    sha_match = bool(gz_sha == manifest["prompts_compact_gz_sha256"])

    with gzip.open(COMPACT_GZ_PATH, "rt", encoding="utf-8") as f:
        compact = json.load(f)

    # Build expected flat ordered list per condition_id
    expected_by_cond: dict[str, list[dict[str, Any]]] = {c: [] for c in CONDITIONS}
    for blk in compact["blocks"]:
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

    total_records_checked = 0
    field_mismatches = 0
    duplicate_keys = 0
    missing_token_counts = 0

    sensitivity_by_model: dict[str, Any] = {}
    attr_diag_by_model: dict[str, Any] = {}

    for slug in MODEL_SLUGS:
        regex_k32_tc: dict[str, list[float]] = {c: [] for c in CONDITIONS}
        strict_k32_tc: dict[str, list[float]] = {c: [] for c in CONDITIONS}
        strict_diff_total = 0
        strict_nonexact_but_regex_hit = 0
        cond_sens: dict[str, Any] = {}
        attr_diag_by_model[slug] = {}

        for cid in CONDITIONS:
            ckpt_path = COLAB_DIR / f"{slug}_{cid}.json.gz"
            with gzip.open(ckpt_path, "rt", encoding="utf-8") as f:
                ckpt = json.load(f)
            recs = ckpt["records"]
            exp_list = expected_by_cond[cid]
            if len(recs) != len(exp_list):
                field_mismatches += abs(len(recs) - len(exp_list)) + 1

            seen_keys: set[tuple[Any, ...]] = set()
            by_k_seed_regex: dict[int, dict[int, list[int]]] = {}
            by_k_seed_strict: dict[int, dict[int, list[int]]] = {}

            # For R04 attribute a vs b diagnostic on COND-1 and COND-4 (K=16, 32 Task_C)
            ab_diag: dict[int, dict[str, Any]] = {
                16: {"both_ok": 0, "a_ok_b_err": 0, "a_err_b_ok": 0, "both_err": 0, "invalid": 0, "pred_a": Counter(), "pred_b": Counter(), "n": 0},
                32: {"both_ok": 0, "a_ok_b_err": 0, "a_err_b_ok": 0, "both_err": 0, "invalid": 0, "pred_a": Counter(), "pred_b": Counter(), "n": 0},
            }

            for rec, exp in zip(recs, exp_list):
                total_records_checked += 1
                key = (rec["condition_id"], int(rec["K"]), int(rec["seed"]), int(rec["item_idx"]), tuple(rec["latent_id"]))
                if key in seen_keys:
                    duplicate_keys += 1
                seen_keys.add(key)

                # Field-by-field exact match check
                for fld in ("condition_id", "rep", "output_mode", "K", "seed", "item_idx", "task", "is_c_subset", "target", "a", "b", "y", "latent_id"):
                    if rec.get(fld) != exp[fld]:
                        field_mismatches += 1
                        break

                if rec.get("input_tokens") is None or rec.get("output_tokens") is None or int(rec["input_tokens"]) <= 0:
                    missing_token_counts += 1

                raw = str(rec.get("raw_output", ""))
                om = rec["output_mode"]
                parsed = parse_prediction(raw, om)
                if om == "OUT-PAIR":
                    regex_ok = int(bool(parsed["valid"] and parsed["a"] == rec["a"] and parsed["b"] == rec["b"]))
                else:
                    regex_ok = int(bool(parsed["valid"] and parsed["y"] == rec["y"]))
                strict_ok = int(raw.strip() == str(rec["target"]).strip())

                if regex_ok != strict_ok:
                    strict_diff_total += 1
                if regex_ok == 1 and strict_ok == 0:
                    strict_nonexact_but_regex_hit += 1

                if rec["task"] == "Task_C" and int(rec["K"]) == 32:
                    sd = int(rec["seed"])
                    by_k_seed_regex.setdefault(32, {}).setdefault(sd, []).append(regex_ok)
                    by_k_seed_strict.setdefault(32, {}).setdefault(sd, []).append(strict_ok)

                if cid in ("COND-1", "COND-4") and rec["task"] == "Task_C" and int(rec["K"]) in (16, 32):
                    d_ab = ab_diag[int(rec["K"])]
                    d_ab["n"] += 1
                    if not parsed["valid"]:
                        d_ab["invalid"] += 1
                        d_ab["both_err"] += 1
                    else:
                        pa, pb = int(parsed["a"]), int(parsed["b"])
                        d_ab["pred_a"][str(pa)] += 1
                        d_ab["pred_b"][str(pb)] += 1
                        a_ok = pa == int(rec["a"])
                        b_ok = pb == int(rec["b"])
                        if a_ok and b_ok:
                            d_ab["both_ok"] += 1
                        elif a_ok and (not b_ok):
                            d_ab["a_ok_b_err"] += 1
                        elif (not a_ok) and b_ok:
                            d_ab["a_err_b_ok"] += 1
                        else:
                            d_ab["both_err"] += 1

            r_seeds = [sum(by_k_seed_regex[32][s]) / len(by_k_seed_regex[32][s]) for s in SEEDS]
            s_seeds = [sum(by_k_seed_strict[32][s]) / len(by_k_seed_strict[32][s]) for s in SEEDS]
            regex_k32_tc[cid] = r_seeds
            strict_k32_tc[cid] = s_seeds
            cond_sens[cid] = {
                "K32_TaskC_regex_mean": seed_summary_stats(r_seeds)["mean"],
                "K32_TaskC_strict_mean": seed_summary_stats(s_seeds)["mean"],
                "delta_strict_minus_regex": seed_summary_stats(s_seeds)["mean"] - seed_summary_stats(r_seeds)["mean"],
            }

            if cid in ("COND-1", "COND-4"):
                attr_diag_by_model[slug][cid] = {}
                for kv in (16, 32):
                    d_ab = ab_diag[kv]
                    n = max(d_ab["n"], 1)
                    attr_diag_by_model[slug][cid][f"K={kv}"] = {
                        "n": d_ab["n"],
                        "both_ok_rate": d_ab["both_ok"] / n,
                        "a_ok_b_err_rate": d_ab["a_ok_b_err"] / n,
                        "a_err_b_ok_rate": d_ab["a_err_b_ok"] / n,
                        "both_err_rate": d_ab["both_err"] / n,
                        "invalid_rate": d_ab["invalid"] / n,
                        "pred_a_dist": {str(v): d_ab["pred_a"].get(str(v), 0) for v in range(4)},
                        "pred_b_dist": {str(v): d_ab["pred_b"].get(str(v), 0) for v in range(4)},
                    }

        d14_r = [a - b for a, b in zip(regex_k32_tc["COND-1"], regex_k32_tc["COND-4"])]
        d14_s = [a - b for a, b in zip(strict_k32_tc["COND-1"], strict_k32_tc["COND-4"])]
        sensitivity_by_model[slug] = {
            "total_records_with_regex_vs_strict_diff": strict_diff_total,
            "regex_hit_but_not_strict_exact": strict_nonexact_but_regex_hit,
            "per_condition_K32_TaskC": cond_sens,
            "paired_K32_COND1_minus_COND4_regex": {**seed_summary_stats(d14_r), "t_95_ci": t_ci_95(d14_r)},
            "paired_K32_COND1_minus_COND4_strict": {**seed_summary_stats(d14_s), "t_95_ci": t_ci_95(d14_s)},
        }

    integrity_all_pass = bool(
        sha_match
        and total_records_checked == 31360
        and field_mismatches == 0
        and duplicate_keys == 0
        and missing_token_counts == 0
    )

    payload = {
        "schema_version": "1.0",
        "project": "llm-covert-boundary",
        "audit_ref": "INDEPENDENT-CYCLE-1BA2 (R01, R04, R07)",
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "elapsed_sec": time.perf_counter() - t0,
        "r01_raw_integrity": {
            "manifest_sha256": manifest_sha,
            "prompts_compact_gz_sha256": gz_sha,
            "sha256_match": sha_match,
            "total_records_checked": total_records_checked,
            "expected_records": 31360,
            "field_mismatches": field_mismatches,
            "duplicate_keys": duplicate_keys,
            "missing_token_counts": missing_token_counts,
            "all_pass": integrity_all_pass,
        },
        "r07_strict_exact_match_sensitivity": sensitivity_by_model,
        "r04_attribute_a_vs_b_asymmetry": attr_diag_by_model,
    }
    OUT_PATH.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(
        f"[Raw Integrity Audit] Done in {payload['elapsed_sec']:.2f}s | "
        f"records={total_records_checked}/31360 all_pass={integrity_all_pass} "
        f"(mismatch={field_mismatches}, dup={duplicate_keys}, miss_tok={missing_token_counts})"
    )
    for slug in MODEL_SLUGS:
        s = sensitivity_by_model[slug]
        dr = s["paired_K32_COND1_minus_COND4_regex"]
        ds = s["paired_K32_COND1_minus_COND4_strict"]
        print(
            f"  {slug}: diff_recs={s['total_records_with_regex_vs_strict_diff']} | "
            f"K32 C1-C4 regex={dr['mean']:+.4f} {[round(x,4) for x in dr['t_95_ci']]} | "
            f"strict={ds['mean']:+.4f} {[round(x,4) for x in ds['t_95_ci']]}"
        )
        for cid in ("COND-1", "COND-4"):
            for kv in ("K=16", "K=32"):
                ab = attr_diag_by_model[slug][cid][kv]
                print(
                    f"    {slug} {cid} {kv}: both_ok={ab['both_ok_rate']:.3f} a_ok_b_err={ab['a_ok_b_err_rate']:.3f} "
                    f"a_err_b_ok={ab['a_err_b_ok_rate']:.3f} both_err={ab['both_err_rate']:.3f} "
                    f"pred_a={ab['pred_a_dist']} pred_b={ab['pred_b_dist']}"
                )


if __name__ == "__main__":
    main()
