"""Cycle 1B-B Human Pilot v2.0 Single-Source Evaluator & Matched-Item Comparator (Patched).

Implements INDEPENDENT-CYCLE-1BB-V2 minor patches:
- Quarantines participants failing consent_confirmed == True,
  no_prior_answer_access_confirmed == True, or exact 12 scored item_id match
  (zero missing, zero duplicate) into `quarantined_participants` (excluded from general stats).
- Primary scoring policy: `selected_before_timeout_counts` (responses selected before
  timeout count as valid under time budget), plus strict sensitivity metric
  `strict_timeout_wrong_joint_acc_mean` (all timed-out items treated as incorrect).
- Explicit `information_condition_matched` flag: True for B1, B2, B3 (fair comparison),
  False for B4 and overall_12 (rule-disclosed human vs non-disclosed model reference).
- Rejects duplicate participant_ids, excludes DEV-SELF* from general stats, flags |timer_drift| > 2.0s.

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
FAIR_COMPARISON_BLOCKS = ["B1", "B2", "B3"]
DRIFT_THRESHOLD_SEC = 2.0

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


def validate_participant_hygiene(pdata: dict[str, Any], expected_item_ids: set[str]) -> list[str]:
    reasons: list[str] = []
    if pdata.get("consent_confirmed") is not True:
        reasons.append("consent_confirmed_not_true")
    if pdata.get("no_prior_answer_access_confirmed") is not True:
        reasons.append("no_prior_answer_access_confirmed_not_true")

    scored_ids = [
        str(r.get("item_id"))
        for r in pdata.get("responses", [])
        if not r.get("is_practice")
    ]
    if len(scored_ids) != len(set(scored_ids)):
        reasons.append("duplicate_scored_item_ids")
    got_set = set(scored_ids)
    missing = sorted(expected_item_ids - got_set)
    extra = sorted(got_set - expected_item_ids)
    if missing:
        reasons.append(f"missing_scored_items:{missing}")
    if extra:
        reasons.append(f"unexpected_scored_items:{extra}")
    return reasons


def score_single_participant(pdata: dict[str, Any], key_data: dict[str, Any]) -> dict[str, Any]:
    answers = key_data["answers"]
    by_block: dict[str, dict[str, Any]] = {
        b: {"joint": 0, "strict_joint": 0, "a_ok": 0, "b_ok": 0, "timeouts": 0, "rts": [], "n": 0}
        for b in BLOCKS
    }
    drift_flags: list[dict[str, Any]] = []
    overall_joint = 0
    overall_strict_joint = 0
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
        timed_out = bool(r.get("timed_out"))
        if ra == ans["a"]:
            b_rec["a_ok"] += 1
        if rb == ans["b"]:
            b_rec["b_ok"] += 1
        if ra == ans["a"] and rb == ans["b"]:
            b_rec["joint"] += 1
            overall_joint += 1
            if not timed_out:
                b_rec["strict_joint"] += 1
                overall_strict_joint += 1
        if timed_out:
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
            "strict_timeout_wrong_joint_acc": br["strict_joint"] / n,
            "a_acc": br["a_ok"] / n,
            "b_acc": br["b_ok"] / n,
            "timeout_rate": br["timeouts"] / n,
            "median_wall_sec": statistics.median(br["rts"]) if br["rts"] else 0.0,
        }

    return {
        "participant_id": pdata["participant_id"],
        "order_id": pdata.get("order_id"),
        "overall_12_joint_acc": overall_joint / max(overall_n, 1),
        "overall_12_strict_timeout_wrong_joint_acc": overall_strict_joint / max(overall_n, 1),
        "by_block": block_metrics,
        "drift_flags": drift_flags,
    }


def evaluate_participant_dir(input_dir: Path, key_path: Path = KEY_PATH) -> dict[str, Any]:
    key_data = json.loads(key_path.read_text(encoding="utf-8"))
    expected_sha = key_data["public_items_sha256"]
    expected_item_ids = set(key_data["answers"].keys())
    matched_baselines = key_data["matched_item_baselines_12q"]

    json_files = sorted(input_dir.glob("*.json"))
    seen_pids: set[str] = set()
    duplicate_pids: list[str] = []
    sha_mismatches: list[str] = []
    quarantined_participants: list[dict[str, Any]] = []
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

        q_reasons = validate_participant_hygiene(pdata, expected_item_ids)
        if q_reasons:
            quarantined_participants.append({
                "file": jf.name,
                "participant_id": pid,
                "reasons": q_reasons,
            })
            continue

        scored = score_single_participant(pdata, key_data)
        if pid.upper().startswith("DEV-SELF"):
            dev_self_records.append(scored)
        else:
            general_records.append(scored)

    if duplicate_pids:
        raise RuntimeError(f"Duplicate participant_id detected and rejected: {duplicate_pids}")

    cluster_by_block: dict[str, Any] = {}
    for b in BLOCKS:
        joints = [rec["by_block"][b]["joint_acc"] for rec in general_records]
        s_joints = [rec["by_block"][b]["strict_timeout_wrong_joint_acc"] for rec in general_records]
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
                "strict_timeout_wrong_joint_acc_mean": seed_summary_stats(s_joints)["mean"],
                "a_acc_mean": seed_summary_stats(a_accs)["mean"],
                "b_acc_mean": seed_summary_stats(b_accs)["mean"],
                "timeout_rate_mean": seed_summary_stats(touts)["mean"],
                "median_wall_sec_across_participants": statistics.median(med_rts),
            }
        else:
            cluster_by_block[b] = None

    overall_human = [rec["overall_12_joint_acc"] for rec in general_records]
    overall_human_strict = [rec["overall_12_strict_timeout_wrong_joint_acc"] for rec in general_records]
    overall_human_mean = seed_summary_stats(overall_human)["mean"] if overall_human else None
    overall_human_strict_mean = seed_summary_stats(overall_human_strict)["mean"] if overall_human_strict else None

    matched_gh: dict[str, Any] = {}
    if overall_human_mean is not None:
        for model_name, mv in matched_baselines.items():
            b_gh = {}
            for b in BLOCKS:
                if cluster_by_block[b] is not None:
                    is_fair = bool(b in FAIR_COMPARISON_BLOCKS)
                    b_gh[b] = {
                        "information_condition_matched": is_fair,
                        "comparison_note": "FAIR_MATCHED_CONDITION" if is_fair else "REFERENCE_ONLY_HUMAN_RULE_DISCLOSED_VS_MODEL_NON_DISCLOSED",
                        "A_model": mv["by_block"][b]["joint_acc"],
                        "A_human_primary": cluster_by_block[b]["joint_acc_mean"],
                        "A_human_strict_timeout_wrong": cluster_by_block[b]["strict_timeout_wrong_joint_acc_mean"],
                        "G_H_model_minus_human_primary": mv["by_block"][b]["joint_acc"] - cluster_by_block[b]["joint_acc_mean"],
                        "G_H_model_minus_human_strict": mv["by_block"][b]["joint_acc"] - cluster_by_block[b]["strict_timeout_wrong_joint_acc_mean"],
                    }
            matched_gh[model_name] = {
                "fair_comparison_blocks": FAIR_COMPARISON_BLOCKS,
                "overall_12_information_condition_matched": False,
                "overall_12_note": "Includes B4 where human receives disclosed rule+example while model does not; use B1/B2/B3 for fair matched comparison.",
                "overall_12_A_model": mv["overall_12_joint_acc"],
                "overall_12_A_human_primary": overall_human_mean,
                "overall_12_A_human_strict_timeout_wrong": overall_human_strict_mean,
                "overall_12_G_H_primary": mv["overall_12_joint_acc"] - overall_human_mean,
                "by_block": b_gh,
            }

    all_drift_flags = [
        {"participant_id": rec["participant_id"], **fl}
        for rec in general_records
        for fl in rec["drift_flags"]
    ]

    return {
        "schema_version": "2.1",
        "project": "llm-covert-boundary",
        "cycle": "Cycle 1B-B Human Pilot v2.0 (Patched)",
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "public_items_sha256": expected_sha,
        "timeout_scoring_policy": {
            "primary": "selected_before_timeout_counts (selections made prior to timeout count as valid under time budget)",
            "sensitivity": "strict_timeout_wrong (all timed_out==True items treated as incorrect)",
        },
        "fair_comparison_blocks": FAIR_COMPARISON_BLOCKS,
        "hygiene_audit": {
            "total_json_files_scanned": len(json_files),
            "general_participants_included": len(general_records),
            "dev_self_excluded_count": len(dev_self_records),
            "quarantined_participants_count": len(quarantined_participants),
            "quarantined_participants": quarantined_participants,
            "duplicate_participant_ids": duplicate_pids,
            "sha256_mismatches": sha_mismatches,
            "timer_drift_flags_gt_2s": all_drift_flags,
        },
        "human_clustered_stats": {
            "overall_12_joint_acc_mean": overall_human_mean,
            "overall_12_strict_timeout_wrong_joint_acc_mean": overall_human_strict_mean,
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
        synth_profiles = [
            ("P01", "ORDER-1", 0.50, 0.0, True, True, False, False),
            ("P02", "ORDER-2", 0.75, 0.0, True, True, False, True),   # 1 timed-out-but-selected item on B1
            ("P03", "ORDER-3", 0.50, 0.0, True, True, False, False),
            ("P04", "ORDER-4", 1.00, 2.5, True, True, False, False),  # drift > 2.0s
            ("DEV-SELF-99", "ORDER-1", 1.00, 0.0, True, True, False, False),  # auto-excluded
            ("BAD-NOCONSENT", "ORDER-1", 1.00, 0.0, False, True, False, False),  # quarantined: no consent
            ("BAD-MISSING", "ORDER-1", 1.00, 0.0, True, True, True, False),      # quarantined: missing 1 item
        ]
        for pid, order_id, b1_rate, drift_val, c_ok, h_ok, drop_last, timeout_first in synth_profiles:
            resps = []
            items_sorted = sorted(answers.items())
            if drop_last:
                items_sorted = items_sorted[:-1]
            for idx, (iid, ans) in enumerate(items_sorted):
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
                    "timed_out": bool(timeout_first and idx == 0),
                    "wall_elapsed_sec": 12.5,
                    "timer_drift_sec": drift_val if idx == 0 else 0.05,
                })
            payload = {
                "schema_version": "2.0",
                "participant_id": pid,
                "order_id": order_id,
                "consent_confirmed": c_ok,
                "no_prior_answer_access_confirmed": h_ok,
                "public_items_sha256": pub_sha,
                "responses": resps,
            }
            (tmp_dir / f"human_pilot_v2_{pid}.json").write_text(json.dumps(payload), encoding="utf-8")

        report = evaluate_participant_dir(tmp_dir, KEY_PATH)

    ha = report["hygiene_audit"]
    qwen_gh = report["matched_item_G_H_comparison"]["qwen25_1p5b"]
    checks = {
        "general_count_eq_4": ha["general_participants_included"] == 4,
        "dev_self_excluded_eq_1": ha["dev_self_excluded_count"] == 1,
        "quarantined_count_eq_2": ha["quarantined_participants_count"] == 2,
        "drift_flag_detected_eq_1": len(ha["timer_drift_flags_gt_2s"]) == 1,
        "timeout_sensitivity_diff_detected": (
            report["human_clustered_stats"]["by_block"]["B1"]["joint_acc_mean"]
            > report["human_clustered_stats"]["by_block"]["B1"]["strict_timeout_wrong_joint_acc_mean"]
        ),
        "b1_b2_b3_fair_and_b4_overall_unmatched": (
            qwen_gh["by_block"]["B1"]["information_condition_matched"] is True
            and qwen_gh["by_block"]["B2"]["information_condition_matched"] is True
            and qwen_gh["by_block"]["B3"]["information_condition_matched"] is True
            and qwen_gh["by_block"]["B4"]["information_condition_matched"] is False
            and qwen_gh["overall_12_information_condition_matched"] is False
        ),
    }
    all_pass = all(checks.values())
    if not all_pass:
        raise RuntimeError(f"Human pilot evaluator selftest failed: {checks}")
    return {
        "dry_run_selftest": True,
        "temp_dir_cleaned_up": True,
        "checks": checks,
        "all_pass": all_pass,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Cycle 1B-B Human Pilot v2.0 Evaluator (Patched).")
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
