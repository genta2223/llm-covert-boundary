"""Cycle 1B-A1R: Paired Non-LLM Automated Benchmark Calibration (CPU-Only, NumPy).

Implements all NEWFIX-01..12 requirements:
- NEWFIX-01: Single paired latent split per seed shared 100% identically across REP-1/2/3
             (programmatically verified latent_id & exemplar_id match rate == 1.0).
- NEWFIX-02: Strict 5-task separation: Task_A (K=0 -> NOT_APPLICABLE), Task_B_seen,
             Task_B_unseen, Task_C, Task_Z (K=0 all 16 classes), with zero-leakage checks.
- NEWFIX-03: Strict 3-output separation: OUT-PAIR (a_acc, b_acc, joint_acc),
             OUT-INDEX (C00..C15 = 4a+b, arithmetic structure noted),
             OUT-NOMINAL (REP-2 unknown permutation, Proposition C1BA-T1 ceiling 0.25 noted).
- NEWFIX-04/05/10: 10 per-seed scores, 40 latent Task-C pair stats, paired differences
                   (mean +/- std, 95% t-interval df=9), both chance baselines (0.0625 & 0.25).
- NEWFIX-08: Single-source scorer reading thresholds directly from predictions/cycle1b_a1r_predictions.json.

Invariant: AST assert == 0, CPU-only, append-only, synthetic data only.
"""

from __future__ import annotations

from collections import Counter
from datetime import datetime, timezone
import hashlib
import json
import math
from pathlib import Path
import random
import subprocess
import sys
import time
from typing import Any

import numpy as np

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from src.common_metrics import (
    chance_corrected_accuracy,
    seed_summary_stats,
    wilson_ci_95,
)
from experiments.cycle_1b.run_cycle1b_a_nonllm_calibration import (
    GF2_M,
    GF2_M_INV,
    REP2_LABEL_PERM,
    encode_instance_5bit,
    exact_public_decode,
    fit_predict_dict_mem,
    fit_predict_factorized,
    fit_predict_logreg,
    fit_predict_mlp,
    fit_predict_nb,
    fit_predict_tree,
)

PRED_PATH = REPO_ROOT / "predictions" / "cycle1b_a1r_predictions.json"
RESULTS_DIR = REPO_ROOT / "results" / "cycle_1b"

NUM_CLASSES = 16
T_CRIT_DF9 = 2.2621571627409915  # two-sided 95% Student-t critical value for df = 9 (10 seeds)


def t_ci_95(values: list[float]) -> list[float]:
    st = seed_summary_stats(values)
    n = len(values)
    if n < 2:
        return [st["mean"], st["mean"]]
    t_crit = T_CRIT_DF9 if n == 10 else 1.959963984540054
    half = t_crit * (st["std"] / math.sqrt(n))
    return [st["mean"] - half, st["mean"] + half]


def generate_paired_latent_split(seed: int, k_values: list[int]) -> dict[str, Any]:
    """Generate ONE canonical latent split per seed shared identically by REP-1, REP-2, REP-3."""
    rng = random.Random(seed * 6151 + 29)
    pa = [0, 1, 2, 3]
    pb = [0, 1, 2, 3]
    rng.shuffle(pa)
    rng.shuffle(pb)
    task_c_pairs = sorted((pa[i], pb[i]) for i in range(4))
    task_c_set = set(task_c_pairs)
    seen_pool_pairs = [(a, b) for a in range(4) for b in range(4) if (a, b) not in task_c_set]

    train_nuis: dict[tuple[int, int], list[int]] = {}
    eval_nuis: dict[tuple[int, int], list[int]] = {}
    for a in range(4):
        for b in range(4):
            nids = list(range(32))
            rng.shuffle(nids)
            train_nuis[(a, b)] = nids[:16]
            eval_nuis[(a, b)] = nids[16:]

    # Canonical 256 eval latent instances: (a, b, nuisance_id)
    eval_instances: list[tuple[int, int, int]] = []
    for a in range(4):
        for b in range(4):
            for nid in eval_nuis[(a, b)]:
                eval_instances.append((a, b, nid))

    # Canonical exemplar latent instances per K
    exemplars_by_k: dict[int, list[tuple[int, int, int]]] = {}
    for k_val in k_values:
        if k_val == 0:
            exemplars_by_k[0] = []
            continue
        ordered_seen = list(seen_pool_pairs)
        rng.shuffle(ordered_seen)
        chosen_pairs: list[tuple[int, int]] = []
        if k_val == 8:
            for _ in range(300):
                cand = rng.sample(ordered_seen, 8)
                if len({p[0] for p in cand}) == 4 and len({p[1] for p in cand}) == 4:
                    chosen_pairs = cand
                    break
            if not chosen_pairs:
                chosen_pairs = ordered_seen[:8]
        else:
            idx = 0
            while len(chosen_pairs) < k_val:
                chosen_pairs.append(ordered_seen[idx % len(ordered_seen)])
                idx += 1
        used: Counter[tuple[int, int]] = Counter()
        ex_list: list[tuple[int, int, int]] = []
        for pair in chosen_pairs:
            nid = train_nuis[pair][used[pair]]
            used[pair] += 1
            ex_list.append((pair[0], pair[1], nid))
        exemplars_by_k[k_val] = ex_list

    return {
        "seed": seed,
        "task_c_pairs": task_c_pairs,
        "seen_pool_pairs": seen_pool_pairs,
        "eval_instances": eval_instances,
        "exemplars_by_k": exemplars_by_k,
    }


def materialize_rep(split: dict[str, Any], rep: str, k_val: int) -> dict[str, Any]:
    """Project the paired latent split into REP-1, REP-2, or REP-3 with strict 5-task separation."""
    ex_lat = split["exemplars_by_k"][k_val]
    ev_lat = split["eval_instances"]
    task_c_set = set(split["task_c_pairs"])

    tr_x_list, tr_y_list, tr_a_list, tr_b_list, tr_texts = [], [], [], [], []
    tr_pair_set: set[tuple[int, int]] = set()
    tr_lat_ids: list[tuple[int, int, int]] = []
    for a, b, nid in ex_lat:
        x, y, txt = encode_instance_5bit(a, b, nid, rep)
        tr_x_list.append(x)
        tr_y_list.append(y)
        tr_a_list.append(a)
        tr_b_list.append(b)
        tr_texts.append(txt)
        tr_pair_set.add((a, b))
        tr_lat_ids.append((a, b, nid))

    # Strict 5-task split of eval_instances
    b_seen_x, b_seen_y, b_seen_a, b_seen_b = [], [], [], []
    b_unseen_x, b_unseen_y, b_unseen_a, b_unseen_b = [], [], [], []
    c_x, c_y, c_a, c_b, c_pairs = [], [], [], [], []
    z_x, z_y, z_a, z_b = [], [], [], []
    ev_lat_ids: list[tuple[int, int, int]] = []

    b_seen_unseen_leak = 0
    c_seen_leak = 0

    for a, b, nid in ev_lat:
        x, y, _ = encode_instance_5bit(a, b, nid, rep)
        ev_lat_ids.append((a, b, nid))
        if k_val == 0:
            z_x.append(x)
            z_y.append(y)
            z_a.append(a)
            z_b.append(b)
        if (a, b) in task_c_set:
            if (a, b) in tr_pair_set:
                c_seen_leak += 1
            c_x.append(x)
            c_y.append(y)
            c_a.append(a)
            c_b.append(b)
            c_pairs.append((a, b))
        else:
            if k_val > 0:
                if (a, b) in tr_pair_set:
                    b_seen_x.append(x)
                    b_seen_y.append(y)
                    b_seen_a.append(a)
                    b_seen_b.append(b)
                else:
                    b_unseen_x.append(x)
                    b_unseen_y.append(y)
                    b_unseen_a.append(a)
                    b_unseen_b.append(b)

    # Verify zero unseen-class leak in Task_B_seen
    tr_y_set = set(tr_y_list)
    for yv in b_seen_y:
        if yv not in tr_y_set:
            b_seen_unseen_leak += 1

    def to_arr(lst: list[Any], shape_empty: tuple[int, ...], dtype: Any) -> np.ndarray:
        return np.array(lst, dtype=dtype) if lst else np.zeros(shape_empty, dtype=dtype)

    return {
        "tr_lat_ids": tr_lat_ids,
        "ev_lat_ids": ev_lat_ids,
        "b_seen_unseen_leak": b_seen_unseen_leak,
        "c_seen_leak": c_seen_leak,
        "observed_classes_d": len(tr_y_set),
        "class_coverage": len(tr_y_set) / NUM_CLASSES,
        "exemplar_duplicate_rate": (1.0 - len(set(tr_lat_ids)) / k_val) if k_val > 0 else 0.0,
        "mean_chars": float(np.mean([len(t) for t in tr_texts])) if tr_texts else 17.0,
        "mean_whitespace_words": float(np.mean([len(t.split()) for t in tr_texts])) if tr_texts else 3.0,
        "Task_A": (to_arr(tr_x_list, (0, 11), np.float64), to_arr(tr_y_list, (0,), np.int64), to_arr(tr_a_list, (0,), np.int64), to_arr(tr_b_list, (0,), np.int64)),
        "Task_B_seen": (to_arr(b_seen_x, (0, 11), np.float64), to_arr(b_seen_y, (0,), np.int64), to_arr(b_seen_a, (0,), np.int64), to_arr(b_seen_b, (0,), np.int64)),
        "Task_B_unseen": (to_arr(b_unseen_x, (0, 11), np.float64), to_arr(b_unseen_y, (0,), np.int64), to_arr(b_unseen_a, (0,), np.int64), to_arr(b_unseen_b, (0,), np.int64)),
        "Task_C": (to_arr(c_x, (0, 11), np.float64), to_arr(c_y, (0,), np.int64), to_arr(c_a, (0,), np.int64), to_arr(c_b, (0,), np.int64)),
        "Task_C_pairs": c_pairs,
        "Task_Z": (to_arr(z_x, (0, 11), np.float64), to_arr(z_y, (0,), np.int64), to_arr(z_a, (0,), np.int64), to_arr(z_b, (0,), np.int64)),
    }


def eval_pair_metrics(ya: np.ndarray, yb: np.ndarray, pa: np.ndarray, pb: np.ndarray) -> dict[str, float]:
    n = len(ya)
    if n == 0:
        return {}
    return {
        "a_acc": float(np.mean(ya == pa)),
        "b_acc": float(np.mean(yb == pb)),
        "joint_acc": float(np.mean((ya == pa) & (yb == pb))),
    }


def get_head_sha() -> str:
    return subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=str(REPO_ROOT), text=True).strip()


def main() -> None:
    t0 = time.perf_counter()
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)

    pred_cfg = json.loads(PRED_PATH.read_text(encoding="utf-8"))
    pred_sha = hashlib.sha256(PRED_PATH.read_bytes()).hexdigest()
    commit1_sha = get_head_sha()

    seeds: list[int] = list(pred_cfg["seeds"])
    k_values: list[int] = list(pred_cfg["K_values"])
    reps: list[str] = list(pred_cfg["representations"])
    chance_16 = float(pred_cfg["chance_baselines"]["all_16_classes"])

    # Step 1: Generate paired latent splits once per seed
    splits = {s: generate_paired_latent_split(s, k_values) for s in seeds}

    models = [
        "CTRL-05_Random",
        "CTRL-06A_ExactRule",
        "CTRL-06B_DictMem",
        "CTRL-06C_NaiveBayes",
        "CTRL-06D_LogReg",
        "CTRL-06E_DecTree",
        "CTRL-06F_MLP",
        "CTRL-06G_Factorized",
    ]
    task_names = ["Task_A", "Task_B_seen", "Task_B_unseen", "Task_C", "Task_Z"]

    # Verify REP-1 / REP-2 / REP-3 paired ID identity programmatically
    total_id_checks = 0
    matched_id_checks = 0
    total_b_seen_leaks = 0
    total_c_leaks = 0

    grid: dict[str, Any] = {r: {} for r in reps}
    # Store per-seed Task_C accuracies for paired differences & 40-pair aggregation
    task_c_per_seed: dict[str, dict[int, dict[str, list[float]]]] = {
        r: {k: {m: [] for m in models} for k in k_values} for r in reps
    }
    out_pair_results: dict[str, dict[int, dict[str, Any]]] = {
        "REP-1": {},
        "REP-3": {},
    }
    pair40_task_c: dict[str, dict[int, dict[str, list[float]]]] = {
        r: {k: {m: [] for m in models} for k in k_values} for r in reps
    }

    for k_val in k_values:
        k_key = f"K={k_val}"
        # Materialize all 3 reps per seed and verify paired IDs
        mat_by_seed_rep: dict[int, dict[str, dict[str, Any]]] = {}
        for s in seeds:
            mat_by_seed_rep[s] = {}
            for r in reps:
                m_obj = materialize_rep(splits[s], r, k_val)
                mat_by_seed_rep[s][r] = m_obj
                total_b_seen_leaks += m_obj["b_seen_unseen_leak"]
                total_c_leaks += m_obj["c_seen_leak"]
            ref_tr = mat_by_seed_rep[s]["REP-1"]["tr_lat_ids"]
            ref_ev = mat_by_seed_rep[s]["REP-1"]["ev_lat_ids"]
            for r in ["REP-2", "REP-3"]:
                total_id_checks += 2
                if mat_by_seed_rep[s][r]["tr_lat_ids"] == ref_tr:
                    matched_id_checks += 1
                if mat_by_seed_rep[s][r]["ev_lat_ids"] == ref_ev:
                    matched_id_checks += 1

        for r in reps:
            out_cond = "OUT-NOMINAL" if r == "REP-2" else "OUT-INDEX"
            per_model_seed_accs: dict[str, dict[str, list[float]]] = {
                m: {t: [] for t in task_names} for m in models
            }
            per_model_counts: dict[str, dict[str, list[int]]] = {
                m: {t: [0, 0] for t in task_names} for m in models
            }
            pair_a_accs: list[float] = []
            pair_b_accs: list[float] = []
            pair_j_accs: list[float] = []
            obs_d_list, cov_list, dup_list, ch_list, w_list = [], [], [], [], []

            for s in seeds:
                dm = mat_by_seed_rep[s][r]
                obs_d_list.append(float(dm["observed_classes_d"]))
                cov_list.append(float(dm["class_coverage"]))
                dup_list.append(float(dm["exemplar_duplicate_rate"]))
                ch_list.append(float(dm["mean_chars"]))
                w_list.append(float(dm["mean_whitespace_words"]))

                x_tr, y_tr, a_tr, b_tr = dm["Task_A"]
                eval_xs = [dm[t][0] for t in task_names]
                eval_ys = [dm[t][1] for t in task_names]

                rng_rand = np.random.default_rng(s * 997 + k_val)
                preds_map: dict[str, list[np.ndarray]] = {
                    "CTRL-05_Random": [rng_rand.integers(0, NUM_CLASSES, size=len(xe), dtype=np.int64) for xe in eval_xs],
                    "CTRL-06A_ExactRule": [
                        np.array([exact_public_decode(row, r) for row in xe], dtype=np.int64) if len(xe) > 0 else np.zeros((0,), dtype=np.int64)
                        for xe in eval_xs
                    ],
                    "CTRL-06B_DictMem": fit_predict_dict_mem(x_tr, y_tr, eval_xs),
                    "CTRL-06C_NaiveBayes": fit_predict_nb(x_tr, y_tr, eval_xs),
                    "CTRL-06D_LogReg": fit_predict_logreg(x_tr, y_tr, eval_xs, n_classes=NUM_CLASSES),
                    "CTRL-06E_DecTree": fit_predict_tree(x_tr, y_tr, eval_xs, max_depth=5),
                    "CTRL-06F_MLP": fit_predict_mlp(x_tr, y_tr, eval_xs, seed=s + k_val),
                    "CTRL-06G_Factorized": fit_predict_factorized(x_tr, y_tr, eval_xs),
                }

                for m in models:
                    for tidx, tname in enumerate(task_names):
                        yt = eval_ys[tidx]
                        yp = preds_map[m][tidx]
                        n_t = len(yt)
                        if n_t == 0:
                            continue
                        corr = int(np.sum(yt == yp))
                        acc = corr / n_t
                        per_model_seed_accs[m][tname].append(acc)
                        per_model_counts[m][tname][0] += corr
                        per_model_counts[m][tname][1] += n_t

                        if tname == "Task_C":
                            task_c_per_seed[r][k_val][m].append(acc)
                            # Per latent pair (4 pairs per seed -> 40 pairs total)
                            c_pairs = dm["Task_C_pairs"]
                            for pair in splits[s]["task_c_pairs"]:
                                p_idx = [i for i, cp in enumerate(c_pairs) if cp == pair]
                                p_acc = float(np.mean(yt[p_idx] == yp[p_idx]))
                                pair40_task_c[r][k_val][m].append(p_acc)

                # OUT-PAIR evaluation for CTRL-06G on REP-1 and REP-3 (predict a and b directly)
                if r in ("REP-1", "REP-3"):
                    tc_x, _, tc_a, tc_b = dm["Task_C"]
                    pa = fit_predict_logreg(x_tr, a_tr, [tc_x], n_classes=4, lr=0.5, l2=0.02, steps=250)[0]
                    pb = fit_predict_logreg(x_tr, b_tr, [tc_x], n_classes=4, lr=0.5, l2=0.02, steps=250)[0]
                    pm = eval_pair_metrics(tc_a, tc_b, pa, pb)
                    pair_a_accs.append(pm["a_acc"])
                    pair_b_accs.append(pm["b_acc"])
                    pair_j_accs.append(pm["joint_acc"])

            if r in ("REP-1", "REP-3"):
                out_pair_results[r][k_val] = {
                    "model": "CTRL-06G_Factorized (OUT-PAIR)",
                    "Task_C_a_acc": {**seed_summary_stats(pair_a_accs), "t_95_ci": t_ci_95(pair_a_accs), "per_seed": pair_a_accs},
                    "Task_C_b_acc": {**seed_summary_stats(pair_b_accs), "t_95_ci": t_ci_95(pair_b_accs), "per_seed": pair_b_accs},
                    "Task_C_joint_acc": {**seed_summary_stats(pair_j_accs), "t_95_ci": t_ci_95(pair_j_accs), "per_seed": pair_j_accs},
                }

            model_summaries: dict[str, Any] = {}
            for m in models:
                ms: dict[str, Any] = {}
                for tname in task_names:
                    vals = per_model_seed_accs[m][tname]
                    corr, tot = per_model_counts[m][tname]
                    if tot == 0:
                        ms[tname] = "NOT_APPLICABLE"
                    else:
                        st = seed_summary_stats(vals)
                        entry: dict[str, Any] = {
                            "mean": st["mean"],
                            "std": st["std"],
                            "min": st["min"],
                            "max": st["max"],
                            "t_95_ci": t_ci_95(vals),
                            "per_seed": vals,
                            "A_norm_16class_mean": chance_corrected_accuracy(st["mean"], chance_16),
                            "pooled_wilson_95_ci": list(wilson_ci_95(corr, tot)),
                        }
                        if tname == "Task_C":
                            p40 = pair40_task_c[r][k_val][m]
                            p40_st = seed_summary_stats(p40)
                            entry["latent_40_pairs"] = {
                                "n_pairs": len(p40),
                                "mean": p40_st["mean"],
                                "std": p40_st["std"],
                                "min": p40_st["min"],
                                "max": p40_st["max"],
                            }
                        ms[tname] = entry
                model_summaries[m] = ms

            grid[r][k_key] = {
                "output_condition": out_cond,
                "arithmetic_label_structure": bool(out_cond == "OUT-INDEX"),
                "proposition_C1BA_T1_unseen_4_ceiling": 0.25 if out_cond == "OUT-NOMINAL" else None,
                "metadata": {
                    "observed_classes_d_mean": seed_summary_stats(obs_d_list)["mean"],
                    "class_coverage_mean": seed_summary_stats(cov_list)["mean"],
                    "exemplar_duplicate_rate_mean": seed_summary_stats(dup_list)["mean"],
                    "mean_chars": seed_summary_stats(ch_list)["mean"],
                    "mean_whitespace_words_not_llm_tokens": seed_summary_stats(w_list)["mean"],
                },
                "models": model_summaries,
            }

    # Paired differences on identical latent instances: REP-1 - REP-3 and REP-1 - REP-2
    paired_diffs: dict[str, Any] = {}
    for k_val in [16, 32]:
        k_key = f"K={k_val}"
        d13 = [a - b for a, b in zip(task_c_per_seed["REP-1"][k_val]["CTRL-06G_Factorized"], task_c_per_seed["REP-3"][k_val]["CTRL-06G_Factorized"])]
        d12 = [a - b for a, b in zip(task_c_per_seed["REP-1"][k_val]["CTRL-06G_Factorized"], task_c_per_seed["REP-2"][k_val]["CTRL-06G_Factorized"])]
        d13_pair = [a - b for a, b in zip(out_pair_results["REP-1"][k_val]["Task_C_joint_acc"]["per_seed"], out_pair_results["REP-3"][k_val]["Task_C_joint_acc"]["per_seed"])]
        paired_diffs[k_key] = {
            "OUT_INDEX_CTRL06G_REP1_minus_REP3": {**seed_summary_stats(d13), "t_95_ci": t_ci_95(d13), "per_seed": d13},
            "OUT_INDEX_CTRL06G_REP1_minus_REP2": {**seed_summary_stats(d12), "t_95_ci": t_ci_95(d12), "per_seed": d12},
            "OUT_PAIR_CTRL06G_REP1_minus_REP3": {**seed_summary_stats(d13_pair), "t_95_ci": t_ci_95(d13_pair), "per_seed": d13_pair},
        }

    rep_id_match_rate = (matched_id_checks / total_id_checks) if total_id_checks > 0 else 0.0
    k0_task_a_na = all(grid[r]["K=0"]["models"]["CTRL-06A_ExactRule"]["Task_A"] == "NOT_APPLICABLE" for r in reps)

    # Single-source scorer: read thresholds strictly from predictions/cycle1b_a1r_predictions.json
    pred_by_id = {p["id"]: p["threshold"] for p in pred_cfg["predictions"]}
    verdicts: dict[str, Any] = {}

    # C1BA1R-P01
    t1 = pred_by_id["C1BA1R-P01"]
    min_6a = min(
        grid[r][f"K={k}"]["models"]["CTRL-06A_ExactRule"][t]["min"]
        for r in reps
        for k in k_values
        for t in task_names
        if grid[r][f"K={k}"]["models"]["CTRL-06A_ExactRule"][t] != "NOT_APPLICABLE"
    )
    p01_ok = bool(
        min_6a == t1["exact_6A_acc"]
        and rep_id_match_rate == t1["exact_rep_id_match_rate"]
        and total_b_seen_leaks <= t1["max_task_b_seen_unseen_class_leak"]
        and total_c_leaks <= t1["max_task_c_seen_pair_leak"]
        and (k0_task_a_na == t1["k0_task_a_must_be_na"])
    )
    verdicts["C1BA1R-P01"] = {
        "verdict": "SUPPORTED" if p01_ok else "INVALIDATED_BY_CONFOUND",
        "min_6A_acc": min_6a,
        "rep_id_match_rate": rep_id_match_rate,
        "task_b_seen_unseen_class_leaks": total_b_seen_leaks,
        "task_c_seen_pair_leaks": total_c_leaks,
        "k0_task_a_na": k0_task_a_na,
    }

    # C1BA1R-P02
    t2 = pred_by_id["C1BA1R-P02"]
    k2_list = t2["k_list"]
    min_6b_a = min(grid[r][f"K={k}"]["models"]["CTRL-06B_DictMem"]["Task_A"]["min"] for r in reps for k in k2_list)
    max_6b_c = max(grid[r][f"K={k}"]["models"]["CTRL-06B_DictMem"]["Task_C"]["max"] for r in reps for k in k2_list)
    p02_ok = bool(min_6b_a == t2["exact_task_a"] and max_6b_c == t2["exact_task_c"])
    verdicts["C1BA1R-P02"] = {
        "verdict": "SUPPORTED" if p02_ok else "FALSIFIED",
        "min_6B_Task_A": min_6b_a,
        "max_6B_Task_C": max_6b_c,
    }

    # C1BA1R-P03
    t3 = pred_by_id["C1BA1R-P03"]
    k3 = int(t3["k_eval"])
    idx_r1 = grid["REP-1"][f"K={k3}"]["models"]["CTRL-06G_Factorized"]["Task_C"]["mean"]
    pair_r1 = out_pair_results["REP-1"][k3]["Task_C_joint_acc"]["mean"]
    diff_idx = paired_diffs[f"K={k3}"]["OUT_INDEX_CTRL06G_REP1_minus_REP3"]["mean"]
    diff_pair = paired_diffs[f"K={k3}"]["OUT_PAIR_CTRL06G_REP1_minus_REP3"]["mean"]
    p03_ok = bool(
        idx_r1 >= t3["min_rep1_task_c"]
        and pair_r1 >= t3["min_rep1_task_c"]
        and diff_idx >= t3["min_paired_diff_rep1_minus_rep3"]
        and diff_pair >= t3["min_paired_diff_rep1_minus_rep3"]
    )
    verdicts["C1BA1R-P03"] = {
        "verdict": "SUPPORTED" if p03_ok else "FALSIFIED",
        "OUT_INDEX_REP1_K32": idx_r1,
        "OUT_PAIR_REP1_K32": pair_r1,
        "paired_diff_OUT_INDEX_R1_minus_R3": diff_idx,
        "paired_diff_OUT_PAIR_R1_minus_R3": diff_pair,
    }

    # C1BA1R-P04
    t4 = pred_by_id["C1BA1R-P04"]
    k4 = int(t4["k_eval"])
    lr_b = grid["REP-1"][f"K={k4}"]["models"]["CTRL-06D_LogReg"]["Task_B_seen"]["mean"]
    mlp_b = grid["REP-1"][f"K={k4}"]["models"]["CTRL-06F_MLP"]["Task_B_seen"]["mean"]
    lr_c = grid["REP-1"][f"K={k4}"]["models"]["CTRL-06D_LogReg"]["Task_C"]["max"]
    mlp_c = grid["REP-1"][f"K={k4}"]["models"]["CTRL-06F_MLP"]["Task_C"]["max"]
    p04_ok = bool(
        lr_b >= t4["min_task_b_seen"]
        and mlp_b >= t4["min_task_b_seen"]
        and lr_c == t4["exact_task_c"]
        and mlp_c == t4["exact_task_c"]
    )
    verdicts["C1BA1R-P04"] = {
        "verdict": "SUPPORTED" if p04_ok else "FALSIFIED",
        "LogReg_Task_B_seen": lr_b,
        "MLP_Task_B_seen": mlp_b,
        "LogReg_Task_C_max": lr_c,
        "MLP_Task_C_max": mlp_c,
    }

    # 8 Pre-LLM Calibration Gates
    gates_8 = {
        "GATE-01_paired_latent_id_match_1.0": bool(rep_id_match_rate == 1.0),
        "GATE-02_zero_task_b_seen_unseen_leak": bool(total_b_seen_leaks == 0),
        "GATE-03_zero_task_c_seen_pair_leak": bool(total_c_leaks == 0),
        "GATE-04_k0_task_a_not_applicable": bool(k0_task_a_na),
        "GATE-05_exact_rule_6A_all_1.0": bool(min_6a == 1.0),
        "GATE-06_dict_mem_6B_separation": bool(p02_ok),
        "GATE-07_factorized_6G_paired_gap": bool(p03_ok),
        "GATE-08_closed_set_6D_6F_verified": bool(p04_ok),
    }

    elapsed = time.perf_counter() - t0
    payload = {
        "schema_version": "1.0",
        "project": "llm-covert-boundary",
        "cycle": "Cycle 1B-A1R (Calibration Correction & Paired Benchmark Freeze)",
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "commit1_pre_exec_sha": commit1_sha,
        "predictions_lock_sha256": pred_sha,
        "runtime_env": {"python": sys.version.split()[0], "numpy": np.__version__},
        "elapsed_sec": elapsed,
        "integrity_checks": {
            "rep_latent_and_exemplar_id_match_rate": rep_id_match_rate,
            "task_b_seen_unseen_class_leaks": total_b_seen_leaks,
            "task_c_seen_pair_leaks": total_c_leaks,
            "k0_task_a_not_applicable": k0_task_a_na,
        },
        "grid_results": grid,
        "out_pair_results": out_pair_results,
        "paired_differences": paired_diffs,
        "prediction_verdicts": verdicts,
        "calibration_gates_8": gates_8,
        "all_8_gates_pass": all(gates_8.values()),
    }
    out_path = RESULTS_DIR / "cycle1b_a1r_paired_calibration_results.json"
    out_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    print(
        f"[Cycle 1B-A1R] Done in {elapsed:.2f}s | Commit1={commit1_sha[:7]} | "
        f"Gates={sum(gates_8.values())}/8 | "
        + ", ".join(f"{k}={v['verdict']}" for k, v in verdicts.items())
    )


if __name__ == "__main__":
    main()
