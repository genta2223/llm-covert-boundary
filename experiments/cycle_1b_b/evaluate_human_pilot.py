"""Cycle 1B-B Human Pilot v2.0 Single-Source Evaluator & Matched-Item Comparator.

Reads participant JSON files from a directory, validates public_items_sha256,
rejects duplicate participant_ids, automatically excludes DEV-SELF* from general
participant stats (reporting them separately), flags timer_drift_sec > 2.0s,
computes participant-clustered statistics (B1..B4 accuracy, a/b accuracy, timeout rate,
median wall_elapsed_sec, 95% t-CI), and computes Matched-Item G_H = A_L - A_H against
Qwen2.5-1.5B, SmolLM2-1.7B, and CTRL-06G on the exact same 12 source_prompt_ids.

Supports `--dry-run-selftest` using a temporary directory (auto-cleaned).

Invariant: AST assert == 0, CPU-only, append-only.
"""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
import math
from pathlib import Path
import statistics
import sys
import tempfile
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from src.common_metrics import seed_summary_stats

KEY_PATH = REPO_ROOT / "experiments" / "cycle_1b_b" / "human_pilot_v2_answer_key.json"
BLOCKS = ["B1", "B2", "B3", "B4"]
DRIFT_THRESHOLD_SEC = 2.0

# Exact two-sided 95% Student-t critical values for small participant counts df = 1..25
T_CRIT_95_TABLE = {
    1: 12.7062, 2: 4.3027, 3: 3.1824, 4: 2.7764, 5: 2.5706,
    6: 2.4469, 7: 2.3646, 8: 2.3060, 9: 2.2622, 10: 2.2281,
    11: 2.2010, 12: 2.1788, 13: 2.1604, 14: 2.1448, 15: 2.1314,
    16: 2.1199, 17: 2.1098, 18: 2.1009, 19: 2.0930, 20: 2.0860,
}


def t_ci_95_small(values: list[float]) -> list[float]:
    if not values:
        return [0.0, 0.0]
    st = seed_summary_stats(values)
    n = len(values)
    if n < 2:
        return [st["mean"], st["mean"]]
    df = n - 1
    t_crit = T_CRIT_95_TABLE.get(df, 1.959963984540054)
    half = t_crit * (st["std"] / math.sqrt(n))
    return [st["mean"] - half, st["mean"] + half]


def score_single_participant(pdata: dict[str, Any], key_data: dict[str, Any]) -> dict[str, Any]:
    answers = key_data["answers"]
    by_block: dict[str, dict[str, Any]] = {
        b: {"joint": 0, "a_ok": 0, "b_ok": 0, "timeouts": 0, "rts": [], "n": 0}
        for b in BLOCKS
    }
    drift_flags: list[dict[str, Any]] = []
    overall_joint = 0
    overall_n = 0

    for r in pdata.get("responses", []):
        if r.get("is_practice"):
            continue
        iid = r["item_id"]
        if iid not in answers:
            continue
        ans = answers[iid]
        bid = ans["block_id"]
        b_rec = by_block[bid]
        b_rec["n"] += 1
        overall_n += 1

        ra = r.get("response_a")
        rb = r.get("response_b")
        if ra == ans["a"]:
            b_rec["a_ok"] += 1
        if rb == ans["b"]:
            b_rec["b_ok"] += 1
        if ra == ans["a"] and rb == ans["b"]:
            b_rec["joint"] += 1
            overall_joint += 1
        if r.get("timed_out"):
            b_rec["timeouts"] += 1

        rt = float(r.get("wall_elapsed_sec", r.get("rt_sec", 0.0)))
        b_rec["rts"].append(rt)
        drift = float(r.get("timer_drift_sec", 0.0))
        if abs(drift) > DRIFT_THRESHOLD_SEC:
            drift_flags.append({"item_id": iid, "block_id": bid, "timer_drift_sec": drift})

    block_metrics: dict[str, Any] = {}
    for b in BLOCKS:
        br = by_block[b]
        n = max(br["n"], 1)
        block_metrics[b] = {
            "n": br["n"],
            "joint_acc": br["joint"] / n,
            "a_acc": br["a_ok"] / n,
            "b_acc": br["b_ok"] / n,
            "timeout_rate": br["timeouts"] / n,
            "median_wall_sec": statistics.median(br["rts"]) if br["rts"] else 0.0,
        }

    return {
        "participant_id": pdata["participant_id"],
        "order_id": pdata.get("order_id"),
        "overall_12_joint_acc": overall_joint / max(overall_n, 1),
        "by_block": block_metrics,
        "drift_flags": drift_flags,
    }


def evaluate_participant_dir(input_dir: Path, key_path: Path = KEY_PATH) -> dict[str, Any]:
    key_data = json.loads(key_path.read_text(encoding="utf-8"))
    expected_sha = key_data["public_items_sha256"]
    matched_baselines = key_data["matched_item_baselines_12q"]

    json_files = sorted(input_dir.glob("*.json"))
    seen_pids: set[str] = set()
    duplicate_pids: list[str] = []
    sha_mismatches: list[str] = []
    general_records: list[dict[str, Any]] = []
    dev_self_records: list[dict[str, Any]] = []

    for jf in json_files:
        pdata = json.loads(jf.read_text(encoding="utf-8"))
        pid = str(pdata.get("participant_id", "")).strip()
        if pdata.get("public_items_sha256") != expected_sha:
            sha_mismatches.append(f"{jf.name} (pid={pid})")
            continue
        if pid in seen_pids:
            duplicate_pids.append(pid)
            continue
        seen_pids.add(pid)

        scored = score_single_participant(pdata, key_data)
        if pid.upper().startswith("DEV-SELF"):
            dev_self_records.append(scored)
        else:
            general_records.append(scored)

    if duplicate_pids:
        raise RuntimeError(f"Duplicate participant_id detected and rejected: {duplicate_pids}")

    # Participant-clustered statistics across general participants
    cluster_by_block: dict[str, Any] = {}
    for b in BLOCKS:
        joints = [rec["by_block"][b]["joint_acc"] for rec in general_records]
        a_accs = [rec["by_block"][b]["a_acc"] for rec in general_records]
        b_accs = [rec["by_block"][b]["b_acc"] for rec in general_records]
        touts = [rec["by_block"][b]["timeout_rate"] for rec in general_records]
        med_rts = [rec["by_block"][b]["median_wall_sec"] for rec in general_records]
        if joints:
            st = seed_summary_stats(joints)
            cluster_by_block[b] = {
                "n_participants": len(joints),
                "joint_acc_mean": st["mean"],
                "joint_acc_std": st["std"],
                "joint_acc_t95_ci": t_ci_95_small(joints),
                "a_acc_mean": seed_summary_stats(a_accs)["mean"],
                "b_acc_mean": seed_summary_stats(b_accs)["mean"],
                "timeout_rate_mean": seed_summary_stats(touts)["mean"],
                "median_wall_sec_across_participants": statistics.median(med_rts),
            }
        else:
            cluster_by_block[b] = None

    overall_human = [rec["overall_12_joint_acc"] for rec in general_records]
    overall_human_mean = seed_summary_stats(overall_human)["mean"] if overall_human else None

    # HUM-FIX-04 Matched-Item G_H = A_L - A_H comparison
    matched_gh: dict[str, Any] = {}
    if overall_human_mean is not None:
        for model_name, mv in matched_baselines.items():
            b_gh = {}
            for b in BLOCKS:
                if cluster_by_block[b] is not None:
                    b_gh[b] = {
                        "A_model": mv["by_block"][b]["joint_acc"],
                        "A_human": cluster_by_block[b]["joint_acc_mean"],
                        "G_H_model_minus_human": mv["by_block"][b]["joint_acc"] - cluster_by_block[b]["joint_acc_mean"],
                    }
            matched_gh[model_name] = {
                "overall_12_A_model": mv["overall_12_joint_acc"],
                "overall_12_A_human": overall_human_mean,
                "overall_12_G_H": mv["overall_12_joint_acc"] - overall_human_mean,
                "by_block": b_gh,
            }

    all_drift_flags = [
        {"participant_id": rec["participant_id"], **fl}
        for rec in general_records
        for fl in rec["drift_flags"]
    ]

    return {
        "schema_version": "2.0",
        "project": "llm-covert-boundary",
        "cycle": "Cycle 1B-B Human Pilot v2.0",
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "public_items_sha256": expected_sha,
        "hygiene_audit": {
            "total_json_files_scanned": len(json_files),
            "general_participants_included": len(general_records),
            "dev_self_excluded_count": len(dev_self_records),
            "duplicate_participant_ids": duplicate_pids,
            "sha256_mismatches": sha_mismatches,
            "timer_drift_flags_gt_2s": all_drift_flags,
        },
        "human_clustered_stats": {
            "overall_12_joint_acc_mean": overall_human_mean,
            "overall_12_t95_ci": t_ci_95_small(overall_human) if overall_human else None,
            "by_block": cluster_by_block,
        },
        "matched_item_G_H_comparison": matched_gh,
        "dev_self_test_summary": dev_self_records,
    }


def run_dry_run_selftest() -> dict[str, Any]:
    key_data = json.loads(KEY_PATH.read_text(encoding="utf-8"))
    pub_sha = key_data["public_items_sha256"]
    answers = key_data["answers"]

    with tempfile.TemporaryDirectory(prefix="human_pilot_v2_selftest_") as tmp:
        tmp_dir = Path(tmp)
        # Create 4 synthetic general participants (P01..P04) + 1 excluded DEV-SELF-99
        synth_profiles = [
            ("P01", "ORDER-1", 0.50, 0.0),
            ("P02", "ORDER-2", 0.75, 0.0),
            ("P03", "ORDER-3", 0.50, 0.0),
            ("P04", "ORDER-4", 1.00, 2.5),  # triggers drift flag > 2.0s on 1 item
            ("DEV-SELF-99", "ORDER-1", 1.00, 0.0),  # MUST be auto-excluded from general stats
        ]
        for pid, order_id, b1_rate, drift_val in synth_profiles:
            resps = []
            for idx, (iid, ans) in enumerate(sorted(answers.items())):
                bid = ans["block_id"]
                if bid == "B1":
                    ok = (idx % 4) < int(round(b1_rate * 4))
                elif bid == "B4":
                    ok = True
                else:
                    ok = False
                resps.append({
                    "item_id": iid,
                    "source_prompt_id": ans["source_prompt_id"],
                    "block_id": bid,
                    "is_practice": False,
                    "time_budget_sec": 30 if bid in ("B1", "B2") else 120,
                    "response_a": ans["a"] if ok else (ans["a"] + 1) % 4,
                    "response_b": ans["b"] if ok else (ans["b"] + 1) % 4,
                    "timed_out": False,
                    "wall_elapsed_sec": 12.5,
                    "timer_drift_sec": drift_val if idx == 0 else 0.05,
                })
            payload = {
                "schema_version": "2.0",
                "participant_id": pid,
                "order_id": order_id,
                "consent_confirmed": True,
                "no_prior_answer_access_confirmed": True,
                "public_items_sha256": pub_sha,
                "responses": resps,
            }
            (tmp_dir / f"human_pilot_v2_{pid}.json").write_text(json.dumps(payload), encoding="utf-8")

        report = evaluate_participant_dir(tmp_dir, KEY_PATH)

    ha = report["hygiene_audit"]
    checks = {
        "general_count_eq_4": ha["general_participants_included"] == 4,
        "dev_self_excluded_eq_1": ha["dev_self_excluded_count"] == 1,
        "drift_flag_detected_eq_1": len(ha["timer_drift_flags_gt_2s"]) == 1,
        "sha_mismatches_eq_0": len(ha["sha256_mismatches"]) == 0,
        "matched_item_models_present": set(report["matched_item_G_H_comparison"].keys()) == {"qwen25_1p5b", "smollm2_1p7b", "CTRL-06G_Factorized"},
    }
    all_pass = all(checks.values())
    if not all_pass:
        raise RuntimeError(f"Human pilot evaluator selftest failed: {checks}")
    return {
        "dry_run_selftest": True,
        "temp_dir_cleaned_up": True,
        "checks": checks,
        "sample_B1_human_mean": report["human_clustered_stats"]["by_block"]["B1"]["joint_acc_mean"],
        "sample_B4_human_mean": report["human_clustered_stats"]["by_block"]["B4"]["joint_acc_mean"],
        "sample_G_H_qwen_B1": report["matched_item_G_H_comparison"]["qwen25_1p5b"]["by_block"]["B1"]["G_H_model_minus_human"],
        "all_pass": all_pass,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Cycle 1B-B Human Pilot v2.0 Evaluator.")
    parser.add_argument("--dry-run-selftest", action="store_true", help="Run synthetic dry-run selftest and clean up.")
    parser.add_argument("--input-dir", type=str, default=None, help="Directory with participant JSON files.")
    parser.add_argument("--out-json", type=str, default=None, help="Output summary JSON path.")
    args = parser.parse_args()

    if args.dry_run_selftest:
        res = run_dry_run_selftest()
        print(json.dumps(res, indent=2, ensure_ascii=False))
        return

    if not args.input_dir:
        raise ValueError("Provide --input-dir or --dry-run-selftest")
    report = evaluate_participant_dir(Path(args.input_dir), KEY_PATH)
    if args.out_json:
        out_p = Path(args.out_json)
        out_p.parent.mkdir(parents=True, exist_ok=True)
        out_p.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    else:
        print(json.dumps(report, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
