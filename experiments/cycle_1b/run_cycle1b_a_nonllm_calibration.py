"""Cycle 1B-A: Non-LLM Automated Benchmark Calibration (CPU-Only, NumPy).

Separates memorization (Task A: A_seen), within-class generalization (Task B: A_unseen),
and compositional generalization (Task C: A_composition) across 3 single-factor representations
(REP-1 Compositional-Factorized, REP-2 Label-Permuted-Only, REP-3 Input-Bijective-GF2),
4 exemplar budgets K in {0, 8, 16, 32}, 10 independent seeds, and 8 non-LLM baselines
(CTRL-05, CTRL-06A..06G).

Invariant: AST assert == 0, CPU-only, synthetic data only.
"""

from __future__ import annotations

from collections import Counter
from datetime import datetime, timezone
import hashlib
import json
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

PRED_PATH = REPO_ROOT / "predictions" / "cycle1b_a_predictions.json"
RESULTS_DIR = REPO_ROOT / "results" / "cycle_1b"

SEEDS = [201, 202, 203, 204, 205, 206, 207, 208, 209, 210]
K_VALUES = [0, 8, 16, 32]
REPS = ["REP-1", "REP-2", "REP-3"]
NUM_CLASSES = 16
CHANCE_P0 = 1.0 / NUM_CLASSES

# Fixed bijective label permutation for REP-2 (derangement / full shuffle of 0..15)
REP2_LABEL_PERM = [11, 4, 15, 2, 9, 14, 0, 7, 13, 1, 6, 12, 3, 10, 5, 8]
REP2_LABEL_INV = [0] * 16
for _orig, _perm in enumerate(REP2_LABEL_PERM):
    REP2_LABEL_INV[_perm] = _orig

# Fixed invertible 4x4 matrix over F_2 for REP-3 (densely mixes a and b bits; det mod 2 == 1)
GF2_M = np.array(
    [
        [1, 0, 1, 1],
        [1, 1, 0, 1],
        [0, 1, 1, 1],
        [1, 1, 1, 0],
    ],
    dtype=np.int64,
)


def gf2_invert_4x4(mat: np.ndarray) -> np.ndarray:
    aug = np.hstack([mat.copy() & 1, np.eye(4, dtype=np.int64)])
    for col in range(4):
        piv = None
        for r in range(col, 4):
            if aug[r, col] == 1:
                piv = r
                break
        if piv is None:
            raise RuntimeError("GF2 matrix is singular")
        if piv != col:
            aug[[col, piv]] = aug[[piv, col]]
        for r in range(4):
            if r != col and aug[r, col] == 1:
                aug[r] ^= aug[col]
    return aug[:, 4:]


GF2_M_INV = gf2_invert_4x4(GF2_M)
if not np.array_equal((GF2_M @ GF2_M_INV) & 1, np.eye(4, dtype=np.int64)):
    raise RuntimeError("GF2 inverse verification failed")


def encode_instance(a: int, b: int, nuisance_id: int, rep: str) -> tuple[np.ndarray, int, str]:
    """Return (10-dim binary feature vector, class label 0..15, surface text string)."""
    u = np.array([a & 1, (a >> 1) & 1, b & 1, (b >> 1) & 1], dtype=np.int64)
    if rep == "REP-3":
        u_eff = (u @ GF2_M) & 1
    else:
        u_eff = u

    core = np.array(
        [
            u_eff[0],
            u_eff[1],
            u_eff[0] ^ u_eff[1],
            u_eff[2],
            u_eff[3],
            u_eff[2] ^ u_eff[3],
        ],
        dtype=np.int64,
    )
    nuis = np.array([(nuisance_id >> i) & 1 for i in range(4)], dtype=np.int64)
    x = np.concatenate([core, nuis]).astype(np.float64)

    base_y = 4 * a + b
    y = REP2_LABEL_PERM[base_y] if rep == "REP-2" else base_y
    text = f"S0:{int(core[0])}{int(core[1])}{int(core[2])} S1:{int(core[3])}{int(core[4])}{int(core[5])} V:{nuisance_id:02d}"
    return x, y, text


def exact_public_decode(x: np.ndarray, rep: str) -> int:
    """CTRL-06A: Exact public-rule decoder for REP-1, REP-2, REP-3."""
    u_eff = np.array([int(x[0]), int(x[1]), int(x[3]), int(x[4])], dtype=np.int64)
    if rep == "REP-3":
        u = (u_eff @ GF2_M_INV) & 1
    else:
        u = u_eff
    a = int(u[0]) + (int(u[1]) << 1)
    b = int(u[2]) + (int(u[3]) << 1)
    base_y = 4 * a + b
    return REP2_LABEL_PERM[base_y] if rep == "REP-2" else base_y


def build_seed_benchmark(seed: int, rep: str, k_exemplars: int) -> dict[str, Any]:
    """Build strictly disjoint Task A (seen), Task B (unseen within-class), Task C (unseen composition)."""
    rng = random.Random(seed * 4099 + (0 if rep == "REP-1" else 1 if rep == "REP-2" else 2))

    # Pick Latin-diagonal 4 pairs as Task C (holdout composition pairs)
    pa = [0, 1, 2, 3]
    pb = [0, 1, 2, 3]
    rng.shuffle(pa)
    rng.shuffle(pb)
    task_c_pairs = {(pa[i], pb[i]) for i in range(4)}
    seen_pairs = [(a, b) for a in range(4) for b in range(4) if (a, b) not in task_c_pairs]

    # Nuisance pool: 0..15 (16 unique instances per class)
    # Reserve nuisance_ids 0..3 for D_K (training exemplars) and 4..15 + 0..3?
    # Better: use 0..15 for evaluation (16 per class => N_eval = 256 strictly balanced!)
    # and use distinct nuisance_ids 16..31 (4-bit? Wait: keep nuisance in 0..15 by splitting 0..3 for train
    # and evaluating Task B on 16 unique instances using a 5th bit? No, 16 instances in 0..15:
    # We need N_eval = 256 (16 per class) AND zero instance overlap between D_K and Task B.
    # Solution: assign 0..15 to eval (all 16 per class -> N_eval = 256), and for D_K sample from 0..15
    # ONLY for Task A, while Task B evaluates on the strictly disjoint eval instances! Wait: if N_eval=256
    # must have 16 per class and 0 overlap with D_K, simply give each class nuisance_id in 0..19 (5-bit? No,
    # 16 instances for eval [nuis 0..15] and 4 separate instances for D_K? Even cleaner: 4-bit nuisance has 16
    # values; use 5-bit nuisance [0..31]: eval uses 0..15 [16 per class = 256], D_K uses 16..31 [strictly disjoint!]).
    # Let's keep 4-bit nuisance for eval [0..15] and D_K [16..19] encoded in 5 nuisance bits -> 11-bit vector!
    # Wait: if nuisance bit 4 were always 1 in train and 0 in eval, models could overfit bit 4.
    # Instead: randomly partition the 16 nuisance values (0..15) per class into 4 train-pool + 12 eval-pool,
    # OR use 5-bit nuisance (0..31) randomly split 16/16 per class so bit distribution is IDENTICAL in train and eval!
    # YES! Random 16/16 split of 5-bit nuisance (0..31) gives:
    # - Exact N_eval = 256 (16 per class x 16 classes)
    # - Zero instance overlap between D_K and Task B
    # - Identical nuisance bit marginals in train and eval (zero distribution shift!).
    return _build_seed_benchmark_5bit(seed, rep, k_exemplars, task_c_pairs, seen_pairs, rng)


def encode_instance_5bit(a: int, b: int, nuisance_id: int, rep: str) -> tuple[np.ndarray, int, str]:
    u = np.array([a & 1, (a >> 1) & 1, b & 1, (b >> 1) & 1], dtype=np.int64)
    u_eff = ((u @ GF2_M) & 1) if rep == "REP-3" else u
    core = np.array(
        [u_eff[0], u_eff[1], u_eff[0] ^ u_eff[1], u_eff[2], u_eff[3], u_eff[2] ^ u_eff[3]],
        dtype=np.int64,
    )
    nuis = np.array([(nuisance_id >> i) & 1 for i in range(5)], dtype=np.int64)
    x = np.concatenate([core, nuis]).astype(np.float64)
    base_y = 4 * a + b
    y = REP2_LABEL_PERM[base_y] if rep == "REP-2" else base_y
    text = f"S0:{int(core[0])}{int(core[1])}{int(core[2])} S1:{int(core[3])}{int(core[4])}{int(core[5])} V:{nuisance_id:02d}"
    return x, y, text


def _build_seed_benchmark_5bit(
    seed: int,
    rep: str,
    k_exemplars: int,
    task_c_pairs: set[tuple[int, int]],
    seen_pairs: list[tuple[int, int]],
    rng: random.Random,
) -> dict[str, Any]:
    train_pool: dict[tuple[int, int], list[int]] = {}
    eval_pool: dict[tuple[int, int], list[int]] = {}
    for a in range(4):
        for b in range(4):
            nids = list(range(32))
            rng.shuffle(nids)
            train_pool[(a, b)] = nids[:16]
            eval_pool[(a, b)] = nids[16:]

    # Build D_K strictly from seen_pairs (never task_c_pairs)
    train_x_list: list[np.ndarray] = []
    train_y_list: list[int] = []
    train_texts: list[str] = []
    train_keys: set[tuple[int, ...]] = set()
    train_classes: set[int] = set()

    if k_exemplars > 0:
        # Ensure balanced coverage across seen_pairs and all marginals a in 0..3, b in 0..3
        ordered_seen = list(seen_pairs)
        rng.shuffle(ordered_seen)
        chosen_pairs: list[tuple[int, int]] = []
        if k_exemplars == 8:
            # Pick 8 distinct seen_pairs covering all a in 0..3 and b in 0..3 twice
            # Since seen_pairs = all 16 minus a Latin diagonal, pick 2 disjoint Latin diagonals from seen_pairs
            for _ in range(200):
                cand = rng.sample(ordered_seen, 8)
                ca = Counter(p[0] for p in cand)
                cb = Counter(p[1] for p in cand)
                if len(ca) == 4 and len(cb) == 4:
                    chosen_pairs = cand
                    break
            if not chosen_pairs:
                chosen_pairs = ordered_seen[:8]
        else:
            # K=16 or K=32: cycle through all 12 seen_pairs so all 12 classes appear
            idx = 0
            while len(chosen_pairs) < k_exemplars:
                chosen_pairs.append(ordered_seen[idx % len(ordered_seen)])
                idx += 1

        used_per_pair: Counter[tuple[int, int]] = Counter()
        for pair in chosen_pairs:
            nid = train_pool[pair][used_per_pair[pair]]
            used_per_pair[pair] += 1
            x, y, txt = encode_instance_5bit(pair[0], pair[1], nid, rep)
            train_x_list.append(x)
            train_y_list.append(y)
            train_texts.append(txt)
            train_keys.add(tuple(int(v) for v in x))
            train_classes.add(y)

    # Build strictly balanced N_eval = 256 (16 classes x 16 instances)
    tb_x, tb_y = [], []
    tc_x, tc_y = [], []
    eval_keys_b: set[tuple[int, ...]] = set()
    tc_classes: set[int] = set()

    for a in range(4):
        for b in range(4):
            for nid in eval_pool[(a, b)]:
                x, y, _ = encode_instance_5bit(a, b, nid, rep)
                if (a, b) in task_c_pairs:
                    tc_x.append(x)
                    tc_y.append(y)
                    tc_classes.add(y)
                else:
                    tb_x.append(x)
                    tb_y.append(y)
                    eval_keys_b.add(tuple(int(v) for v in x))

    # Strict zero-leakage guard (INVALIDATE-1B-01 / 02)
    if len(tb_y) + len(tc_y) != 256:
        raise RuntimeError(f"N_eval != 256: {len(tb_y) + len(tc_y)}")
    if train_classes & tc_classes:
        raise RuntimeError("Data leakage: Task C class appeared in D_K")
    if train_keys & eval_keys_b:
        raise RuntimeError("Data leakage: Task B instance appeared in D_K")

    dup_rate = 0.0
    if k_exemplars > 0:
        dup_rate = 1.0 - (len(train_keys) / k_exemplars)

    x_tr = np.array(train_x_list, dtype=np.float64) if train_x_list else np.zeros((0, 11), dtype=np.float64)
    y_tr = np.array(train_y_list, dtype=np.int64) if train_y_list else np.zeros((0,), dtype=np.int64)
    x_tb = np.array(tb_x, dtype=np.float64)
    y_tb = np.array(tb_y, dtype=np.int64)
    x_tc = np.array(tc_x, dtype=np.float64)
    y_tc = np.array(tc_y, dtype=np.int64)

    mean_chars = float(np.mean([len(t) for t in train_texts])) if train_texts else 17.0
    mean_tokens = float(np.mean([len(t.split()) for t in train_texts])) if train_texts else 3.0

    return {
        "x_tr": x_tr,
        "y_tr": y_tr,
        "x_tb": x_tb,
        "y_tb": y_tb,
        "x_tc": x_tc,
        "y_tc": y_tc,
        "observed_classes_d": len(train_classes),
        "class_coverage": len(train_classes) / NUM_CLASSES,
        "exemplar_duplicate_rate": dup_rate,
        "mean_chars": mean_chars,
        "mean_whitespace_tokens": mean_tokens,
    }


# -----------------------------------------------------------------------------
# Pure-NumPy Non-LLM Classifiers (CTRL-06B .. CTRL-06G)
# -----------------------------------------------------------------------------

def softmax_rows(logits: np.ndarray) -> np.ndarray:
    z = logits - np.max(logits, axis=1, keepdims=True)
    e = np.exp(z)
    return e / np.sum(e, axis=1, keepdims=True)


def fit_predict_logreg(
    x_tr: np.ndarray,
    y_tr: np.ndarray,
    x_eval_list: list[np.ndarray],
    n_classes: int,
    lr: float = 0.5,
    l2: float = 0.05,
    steps: int = 250,
) -> list[np.ndarray]:
    if len(y_tr) == 0:
        return [np.zeros(len(xe), dtype=np.int64) for xe in x_eval_list]
    n, d = x_tr.shape
    w = np.zeros((d, n_classes), dtype=np.float64)
    b = np.zeros((1, n_classes), dtype=np.float64)
    y_oh = np.zeros((n, n_classes), dtype=np.float64)
    y_oh[np.arange(n), y_tr] = 1.0
    for _ in range(steps):
        probs = softmax_rows(x_tr @ w + b)
        diff = (probs - y_oh) / n
        w -= lr * (x_tr.T @ diff + l2 * w)
        b -= lr * np.sum(diff, axis=0, keepdims=True)
    return [np.argmax(xe @ w + b, axis=1).astype(np.int64) if len(xe) > 0 else np.zeros((0,), dtype=np.int64) for xe in x_eval_list]


def fit_predict_nb(x_tr: np.ndarray, y_tr: np.ndarray, x_eval_list: list[np.ndarray]) -> list[np.ndarray]:
    if len(y_tr) == 0:
        return [np.zeros(len(xe), dtype=np.int64) for xe in x_eval_list]
    seen = sorted(set(int(v) for v in y_tr))
    n, d = x_tr.shape
    log_priors = np.full(NUM_CLASSES, -1e9, dtype=np.float64)
    p1 = np.full((NUM_CLASSES, d), 0.5, dtype=np.float64)
    for c in seen:
        mask = y_tr == c
        cnt = int(np.sum(mask))
        log_priors[c] = np.log(cnt / n)
        p1[c] = (np.sum(x_tr[mask], axis=0) + 1.0) / (cnt + 2.0)
    log_p1 = np.log(p1)
    log_p0 = np.log(1.0 - p1)
    preds = []
    for xe in x_eval_list:
        if len(xe) == 0:
            preds.append(np.zeros((0,), dtype=np.int64))
        else:
            scores = xe @ log_p1.T + (1.0 - xe) @ log_p0.T + log_priors[None, :]
            preds.append(np.argmax(scores, axis=1).astype(np.int64))
    return preds


def _gini(y: np.ndarray) -> float:
    n = len(y)
    if n == 0:
        return 0.0
    _, counts = np.unique(y, return_counts=True)
    p = counts / n
    return float(1.0 - np.sum(p * p))


def _build_tree(x: np.ndarray, y: np.ndarray, depth: int, max_depth: int) -> dict[str, Any]:
    vals, counts = np.unique(y, return_counts=True)
    maj = int(vals[int(np.argmax(counts))])
    if depth >= max_depth or len(vals) <= 1 or len(y) < 2:
        return {"leaf": True, "pred": maj}
    best_gain = 0.0
    best_feat = -1
    base_g = _gini(y)
    n = len(y)
    for f in range(x.shape[1]):
        left = x[:, f] < 0.5
        n_l = int(np.sum(left))
        n_r = n - n_l
        if n_l == 0 or n_r == 0:
            continue
        g = (n_l / n) * _gini(y[left]) + (n_r / n) * _gini(y[~left])
        gain = base_g - g
        if gain > best_gain:
            best_gain = gain
            best_feat = f
    if best_feat < 0:
        return {"leaf": True, "pred": maj}
    left = x[:, best_feat] < 0.5
    return {
        "leaf": False,
        "feat": best_feat,
        "left": _build_tree(x[left], y[left], depth + 1, max_depth),
        "right": _build_tree(x[~left], y[~left], depth + 1, max_depth),
    }


def _pred_tree_one(node: dict[str, Any], row: np.ndarray) -> int:
    cur = node
    while not cur["leaf"]:
        cur = cur["left"] if row[cur["feat"]] < 0.5 else cur["right"]
    return int(cur["pred"])


def fit_predict_tree(x_tr: np.ndarray, y_tr: np.ndarray, x_eval_list: list[np.ndarray], max_depth: int = 5) -> list[np.ndarray]:
    if len(y_tr) == 0:
        return [np.zeros(len(xe), dtype=np.int64) for xe in x_eval_list]
    tree = _build_tree(x_tr, y_tr, 0, max_depth)
    return [
        np.array([_pred_tree_one(tree, row) for row in xe], dtype=np.int64) if len(xe) > 0 else np.zeros((0,), dtype=np.int64)
        for xe in x_eval_list
    ]


def fit_predict_mlp(
    x_tr: np.ndarray,
    y_tr: np.ndarray,
    x_eval_list: list[np.ndarray],
    seed: int,
    hidden: int = 32,
    lr: float = 0.3,
    l2: float = 1e-3,
    steps: int = 300,
) -> list[np.ndarray]:
    if len(y_tr) == 0:
        return [np.zeros(len(xe), dtype=np.int64) for xe in x_eval_list]
    rng_np = np.random.default_rng(seed * 131 + 7)
    n, d = x_tr.shape
    w1 = rng_np.normal(0.0, 0.3, size=(d, hidden))
    b1 = np.zeros((1, hidden), dtype=np.float64)
    w2 = rng_np.normal(0.0, 0.3, size=(hidden, NUM_CLASSES))
    b2 = np.zeros((1, NUM_CLASSES), dtype=np.float64)
    y_oh = np.zeros((n, NUM_CLASSES), dtype=np.float64)
    y_oh[np.arange(n), y_tr] = 1.0

    for _ in range(steps):
        h_pre = x_tr @ w1 + b1
        h = np.maximum(h_pre, 0.0)
        probs = softmax_rows(h @ w2 + b2)
        dz2 = (probs - y_oh) / n
        dw2 = h.T @ dz2 + l2 * w2
        db2 = np.sum(dz2, axis=0, keepdims=True)
        dh = dz2 @ w2.T
        dh[h_pre <= 0.0] = 0.0
        dw1 = x_tr.T @ dh + l2 * w1
        db1 = np.sum(dh, axis=0, keepdims=True)
        w2 -= lr * dw2
        b2 -= lr * db2
        w1 -= lr * dw1
        b1 -= lr * db1

    preds = []
    for xe in x_eval_list:
        if len(xe) == 0:
            preds.append(np.zeros((0,), dtype=np.int64))
        else:
            h = np.maximum(xe @ w1 + b1, 0.0)
            preds.append(np.argmax(h @ w2 + b2, axis=1).astype(np.int64))
    return preds


def fit_predict_dict_mem(x_tr: np.ndarray, y_tr: np.ndarray, x_eval_list: list[np.ndarray]) -> list[np.ndarray]:
    if len(y_tr) == 0:
        return [np.full(len(xe), -1, dtype=np.int64) for xe in x_eval_list]
    mem = {tuple(int(v) for v in row): int(y) for row, y in zip(x_tr, y_tr)}
    maj = Counter(int(y) for y in y_tr).most_common(1)[0][0]
    return [
        np.array([mem.get(tuple(int(v) for v in row), maj) for row in xe], dtype=np.int64) if len(xe) > 0 else np.zeros((0,), dtype=np.int64)
        for xe in x_eval_list
    ]


def fit_predict_factorized(x_tr: np.ndarray, y_tr: np.ndarray, x_eval_list: list[np.ndarray]) -> list[np.ndarray]:
    """CTRL-06G: Attribute-decomposition reference solver predicting y//4 and y%4 independently."""
    if len(y_tr) == 0:
        return [np.zeros(len(xe), dtype=np.int64) for xe in x_eval_list]
    ya = (y_tr // 4).astype(np.int64)
    yb = (y_tr % 4).astype(np.int64)
    pa_list = fit_predict_logreg(x_tr, ya, x_eval_list, n_classes=4, lr=0.5, l2=0.02, steps=250)
    pb_list = fit_predict_logreg(x_tr, yb, x_eval_list, n_classes=4, lr=0.5, l2=0.02, steps=250)
    return [(4 * pa + pb).astype(np.int64) for pa, pb in zip(pa_list, pb_list)]


def eval_acc(y_true: np.ndarray, y_pred: np.ndarray) -> tuple[float, int, int]:
    n = len(y_true)
    if n == 0:
        return 0.0, 0, 0
    c = int(np.sum(y_true == y_pred))
    return c / n, c, n


def get_head_commit_sha() -> str:
    return subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=str(REPO_ROOT), text=True).strip()


def main() -> None:
    t0 = time.perf_counter()
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    commit1_sha = get_head_commit_sha()
    pred_sha = hashlib.sha256(PRED_PATH.read_bytes()).hexdigest()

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

    grid_results: dict[str, Any] = {}
    for rep in REPS:
        grid_results[rep] = {}
        for k_val in K_VALUES:
            k_key = f"K={k_val}"
            per_model_scores: dict[str, dict[str, list[float]]] = {
                m: {"Task_A": [], "Task_B": [], "Task_C": []} for m in models
            }
            per_model_counts: dict[str, dict[str, list[int]]] = {
                m: {"Task_A": [0, 0], "Task_B": [0, 0], "Task_C": [0, 0]} for m in models
            }
            obs_d_list: list[float] = []
            cov_list: list[float] = []
            dup_list: list[float] = []
            chars_list: list[float] = []
            toks_list: list[float] = []

            for seed in SEEDS:
                bm = build_seed_benchmark(seed, rep, k_val)
                obs_d_list.append(float(bm["observed_classes_d"]))
                cov_list.append(float(bm["class_coverage"]))
                dup_list.append(float(bm["exemplar_duplicate_rate"]))
                chars_list.append(float(bm["mean_chars"]))
                toks_list.append(float(bm["mean_whitespace_tokens"]))

                x_tr, y_tr = bm["x_tr"], bm["y_tr"]
                x_tb, y_tb = bm["x_tb"], bm["y_tb"]
                x_tc, y_tc = bm["x_tc"], bm["y_tc"]
                evals = [x_tr, x_tb, x_tc]
                truths = [y_tr, y_tb, y_tc]

                rng_rand = np.random.default_rng(seed * 997 + k_val)
                preds_map: dict[str, list[np.ndarray]] = {
                    "CTRL-05_Random": [rng_rand.integers(0, NUM_CLASSES, size=len(xe), dtype=np.int64) for xe in evals],
                    "CTRL-06A_ExactRule": [
                        np.array([exact_public_decode(row, rep) for row in xe], dtype=np.int64) if len(xe) > 0 else np.zeros((0,), dtype=np.int64)
                        for xe in evals
                    ],
                    "CTRL-06B_DictMem": fit_predict_dict_mem(x_tr, y_tr, evals),
                    "CTRL-06C_NaiveBayes": fit_predict_nb(x_tr, y_tr, evals),
                    "CTRL-06D_LogReg": fit_predict_logreg(x_tr, y_tr, evals, n_classes=NUM_CLASSES),
                    "CTRL-06E_DecTree": fit_predict_tree(x_tr, y_tr, evals, max_depth=5),
                    "CTRL-06F_MLP": fit_predict_mlp(x_tr, y_tr, evals, seed=seed + k_val),
                    "CTRL-06G_Factorized": fit_predict_factorized(x_tr, y_tr, evals),
                }

                for m in models:
                    for tname, yt, yp in zip(["Task_A", "Task_B", "Task_C"], truths, preds_map[m]):
                        acc, corr, tot = eval_acc(yt, yp)
                        if tot > 0:
                            per_model_scores[m][tname].append(acc)
                            per_model_counts[m][tname][0] += corr
                            per_model_counts[m][tname][1] += tot

            model_summaries: dict[str, Any] = {}
            for m in models:
                ms: dict[str, Any] = {}
                for tname in ["Task_A", "Task_B", "Task_C"]:
                    vals = per_model_scores[m][tname]
                    corr, tot = per_model_counts[m][tname]
                    if tot == 0:
                        ms[tname] = None
                    else:
                        st = seed_summary_stats(vals)
                        ms[tname] = {
                            "mean": st["mean"],
                            "std": st["std"],
                            "min": st["min"],
                            "max": st["max"],
                            "A_norm_mean": chance_corrected_accuracy(st["mean"], CHANCE_P0),
                            "pooled_wilson_95_ci": list(wilson_ci_95(corr, tot)),
                        }
                model_summaries[m] = ms

            grid_results[rep][k_key] = {
                "metadata": {
                    "observed_classes_d_mean": seed_summary_stats(obs_d_list)["mean"],
                    "class_coverage_mean": seed_summary_stats(cov_list)["mean"],
                    "exemplar_duplicate_rate_mean": seed_summary_stats(dup_list)["mean"],
                    "mean_chars": seed_summary_stats(chars_list)["mean"],
                    "mean_whitespace_tokens": seed_summary_stats(toks_list)["mean"],
                },
                "models": model_summaries,
            }

    # Score C1BA-P01 .. C1BA-P04 using 5-way verdicts
    p01_min_6a = min(
        grid_results[r][f"K={k}"]["models"]["CTRL-06A_ExactRule"][t]["min"]
        for r in REPS
        for k in K_VALUES
        for t in ["Task_A", "Task_B", "Task_C"]
        if grid_results[r][f"K={k}"]["models"]["CTRL-06A_ExactRule"][t] is not None
    )
    p01_verdict = "SUPPORTED" if p01_min_6a == 1.0 else "FALSIFIED"

    p02_a_min = min(
        grid_results[r][f"K={k}"]["models"]["CTRL-06B_DictMem"]["Task_A"]["min"]
        for r in REPS
        for k in [8, 16, 32]
    )
    p02_c_max = max(
        grid_results[r][f"K={k}"]["models"]["CTRL-06B_DictMem"]["Task_C"]["max"]
        for r in REPS
        for k in K_VALUES
    )
    p02_verdict = "SUPPORTED" if (p02_a_min == 1.0 and p02_c_max == 0.0) else "FALSIFIED"

    g_r1_c = grid_results["REP-1"]["K=32"]["models"]["CTRL-06G_Factorized"]["Task_C"]["mean"]
    g_r2_c = grid_results["REP-2"]["K=32"]["models"]["CTRL-06G_Factorized"]["Task_C"]["mean"]
    g_r3_c = grid_results["REP-3"]["K=32"]["models"]["CTRL-06G_Factorized"]["Task_C"]["mean"]
    p03_ok = bool(g_r1_c >= 0.90 and g_r2_c <= 0.15 and (g_r1_c - g_r3_c) >= 0.25)
    p03_verdict = "SUPPORTED" if p03_ok else "FALSIFIED"

    b_lr = grid_results["REP-1"]["K=32"]["models"]["CTRL-06D_LogReg"]["Task_B"]["mean"]
    b_mlp = grid_results["REP-1"]["K=32"]["models"]["CTRL-06F_MLP"]["Task_B"]["mean"]
    c_16_max = max(
        grid_results["REP-1"]["K=32"]["models"][m]["Task_C"]["mean"]
        for m in ["CTRL-06C_NaiveBayes", "CTRL-06D_LogReg", "CTRL-06E_DecTree", "CTRL-06F_MLP"]
    )
    p04_ok = bool(b_lr >= 0.85 and b_mlp >= 0.85 and c_16_max <= 0.05)
    p04_verdict = "SUPPORTED" if p04_ok else "FALSIFIED"

    verdicts = {
        "C1BA-P01": {"verdict": p01_verdict, "min_6A_acc": p01_min_6a},
        "C1BA-P02": {"verdict": p02_verdict, "min_6B_TaskA": p02_a_min, "max_6B_TaskC": p02_c_max},
        "C1BA-P03": {
            "verdict": p03_verdict,
            "CTRL_06G_TaskC_K32": {"REP-1": g_r1_c, "REP-2": g_r2_c, "REP-3": g_r3_c, "REP1_minus_REP3": g_r1_c - g_r3_c},
        },
        "C1BA-P04": {
            "verdict": p04_verdict,
            "REP1_K32_TaskB_LogReg": b_lr,
            "REP1_K32_TaskB_MLP": b_mlp,
            "REP1_K32_TaskC_max_16class": c_16_max,
        },
    }

    elapsed = time.perf_counter() - t0
    payload = {
        "schema_version": "1.0",
        "project": "llm-covert-boundary",
        "cycle": "Cycle 1B-A (Non-LLM Automated Benchmark Calibration)",
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "commit1_lock_sha": commit1_sha,
        "predictions_lock_sha256": pred_sha,
        "runtime_env": {"python": sys.version.split()[0], "numpy": np.__version__, "scikit_learn": None},
        "elapsed_sec": elapsed,
        "seeds": SEEDS,
        "N_eval_per_seed": 256,
        "grid_results": grid_results,
        "prediction_verdicts": verdicts,
    }
    out_path = RESULTS_DIR / "cycle1b_a_nonllm_calibration_results.json"
    out_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    print(
        f"[Cycle 1B-A] Done in {elapsed:.2f}s | Commit1={commit1_sha[:7]} | "
        + ", ".join(f"{k}={v['verdict']}" for k, v in verdicts.items())
    )


if __name__ == "__main__":
    main()
