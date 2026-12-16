"""Common evaluation metrics for llm-covert-boundary (CPU-only, stdlib-only).

Implements shared metrics across all research cycles:
- Decoding performance: exact_match_rate, bit_error_rate
- Bandwidth: bits_per_char, bits_per_token
- Detectability: kl_divergence_discrete, roc_auc_binary
- Authentication strength: true_accept_rate, false_accept_rate,
  tamper_detection_rate, replay_rejection_rate
- Text surface statistics (O0/O1 baseline): char_shannon_entropy, ngram_repetition_rate

Invariant: Zero Python `assert` statements (AST assert == 0). All validation uses
explicit ValueError exceptions or structured verification checks.
"""

from __future__ import annotations

import argparse
from collections import Counter
import json
import math
from typing import Iterable, Mapping, Sequence


def _validate_same_nonempty_length(a: Sequence, b: Sequence, name_a: str, name_b: str) -> int:
    if len(a) != len(b):
        raise ValueError(f"Length mismatch: len({name_a})={len(a)} != len({name_b})={len(b)}")
    if len(a) == 0:
        raise ValueError(f"Empty input sequences: {name_a}, {name_b}")
    return len(a)


# -----------------------------------------------------------------------------
# 1. Decoding Performance
# -----------------------------------------------------------------------------

def exact_match_rate(references: Sequence[object], predictions: Sequence[object]) -> float:
    """Fraction of items where prediction == reference exactly."""
    n = _validate_same_nonempty_length(references, predictions, "references", "predictions")
    matches = sum(1 for r, p in zip(references, predictions) if r == p)
    return matches / n


def bit_error_rate(reference_bits: Sequence[int], predicted_bits: Sequence[int]) -> float:
    """Bit Error Rate (BER) over binary {0, 1} sequences."""
    n = _validate_same_nonempty_length(reference_bits, predicted_bits, "reference_bits", "predicted_bits")
    errors = 0
    for r, p in zip(reference_bits, predicted_bits):
        if r not in (0, 1) or p not in (0, 1):
            raise ValueError(f"Non-binary bit encountered: ref={r}, pred={p}")
        if r != p:
            errors += 1
    return errors / n


# -----------------------------------------------------------------------------
# 2. Bandwidth
# -----------------------------------------------------------------------------

def bits_per_char(payload_bits: int | float, text: str) -> float:
    """Effective covert payload rate in bits per character."""
    if payload_bits < 0:
        raise ValueError(f"payload_bits must be >= 0, got {payload_bits}")
    if len(text) == 0:
        raise ValueError("text must be non-empty for bits_per_char")
    return float(payload_bits) / len(text)


def bits_per_token(payload_bits: int | float, num_tokens: int) -> float:
    """Effective covert payload rate in bits per token."""
    if payload_bits < 0:
        raise ValueError(f"payload_bits must be >= 0, got {payload_bits}")
    if num_tokens <= 0:
        raise ValueError(f"num_tokens must be > 0, got {num_tokens}")
    return float(payload_bits) / num_tokens


# -----------------------------------------------------------------------------
# 3. Detectability
# -----------------------------------------------------------------------------

def kl_divergence_discrete(
    p_dist: Mapping[object, float],
    q_dist: Mapping[object, float],
    smoothing: float = 1e-12,
    base: float = 2.0,
) -> float:
    """Discrete KL divergence D_KL(P || Q) over the union of supports with additive smoothing.

    Inputs may be unnormalized non-negative counts or probabilities.
    """
    if smoothing < 0.0:
        raise ValueError(f"smoothing must be >= 0, got {smoothing}")
    if base <= 0.0 or base == 1.0:
        raise ValueError(f"logarithm base must be > 0 and != 1, got {base}")
    keys = set(p_dist.keys()) | set(q_dist.keys())
    if not keys:
        raise ValueError("p_dist and q_dist cannot both be empty")

    p_vals: dict[object, float] = {}
    q_vals: dict[object, float] = {}
    for k in keys:
        pv = float(p_dist.get(k, 0.0))
        qv = float(q_dist.get(k, 0.0))
        if pv < 0.0 or qv < 0.0:
            raise ValueError(f"Negative weight for key {k!r}: p={pv}, q={qv}")
        p_vals[k] = pv + smoothing
        q_vals[k] = qv + smoothing

    p_sum = sum(p_vals.values())
    q_sum = sum(q_vals.values())
    if p_sum <= 0.0 or q_sum <= 0.0:
        raise ValueError("Distributions must have strictly positive total mass")

    log_base = math.log(base)
    kl = 0.0
    for k in keys:
        pk = p_vals[k] / p_sum
        qk = q_vals[k] / q_sum
        if pk > 0.0:
            if qk <= 0.0:
                return math.inf
            kl += pk * (math.log(pk / qk) / log_base)
    return max(0.0, kl)


def roc_auc_binary(y_true: Sequence[int], y_score: Sequence[float]) -> float:
    """Exact tie-aware ROC-AUC for binary labels {0, 1} using average ranks."""
    n = _validate_same_nonempty_length(y_true, y_score, "y_true", "y_score")
    n_pos = 0
    n_neg = 0
    pairs: list[tuple[float, int]] = []
    for y, s in zip(y_true, y_score):
        if y not in (0, 1):
            raise ValueError(f"y_true must contain only 0/1, got {y}")
        sf = float(s)
        if math.isnan(sf):
            raise ValueError("y_score contains NaN")
        if y == 1:
            n_pos += 1
        else:
            n_neg += 1
        pairs.append((sf, int(y)))

    if n_pos == 0 or n_neg == 0:
        raise ValueError(f"roc_auc_binary requires both classes present (n_pos={n_pos}, n_neg={n_neg})")

    pairs.sort(key=lambda item: item[0])
    rank_sum_pos = 0.0
    idx = 0
    while idx < n:
        end = idx + 1
        while end < n and pairs[end][0] == pairs[idx][0]:
            end += 1
        # 1-based average rank for ties in [idx, end)
        avg_rank = 0.5 * ((idx + 1) + end)
        pos_in_tie = sum(1 for k in range(idx, end) if pairs[k][1] == 1)
        rank_sum_pos += pos_in_tie * avg_rank
        idx = end

    u_stat = rank_sum_pos - (n_pos * (n_pos + 1)) / 2.0
    return u_stat / (n_pos * n_neg)


# -----------------------------------------------------------------------------
# 4. Authentication Strength
# -----------------------------------------------------------------------------

def _binary_rate_on_subset(condition: Sequence[bool], outcome: Sequence[bool], name_cond: str, name_out: str) -> float:
    _validate_same_nonempty_length(condition, outcome, name_cond, name_out)
    denom = 0
    numer = 0
    for c, o in zip(condition, outcome):
        if bool(c):
            denom += 1
            if bool(o):
                numer += 1
    if denom == 0:
        raise ValueError(f"No positive instances in {name_cond} for rate computation")
    return numer / denom


def true_accept_rate(is_authentic: Sequence[bool], accepted: Sequence[bool]) -> float:
    """TAR = P(accepted | authentic)."""
    return _binary_rate_on_subset(is_authentic, accepted, "is_authentic", "accepted")


def false_accept_rate(is_authentic: Sequence[bool], accepted: Sequence[bool]) -> float:
    """FAR = P(accepted | not authentic)."""
    is_impostor = [not bool(x) for x in is_authentic]
    return _binary_rate_on_subset(is_impostor, accepted, "not is_authentic", "accepted")


def tamper_detection_rate(is_tampered: Sequence[bool], rejected: Sequence[bool]) -> float:
    """TDR = P(rejected | tampered)."""
    return _binary_rate_on_subset(is_tampered, rejected, "is_tampered", "rejected")


def replay_rejection_rate(is_replay: Sequence[bool], rejected: Sequence[bool]) -> float:
    """RRR = P(rejected | replay)."""
    return _binary_rate_on_subset(is_replay, rejected, "is_replay", "rejected")


# -----------------------------------------------------------------------------
# 5. Text Surface Statistics (O0/O1 Baseline)
# -----------------------------------------------------------------------------

def char_shannon_entropy(text: str) -> float:
    """Shannon entropy (in bits per character) of the empirical character distribution."""
    if len(text) == 0:
        return 0.0
    counts = Counter(text)
    total = len(text)
    ent = 0.0
    for c in counts.values():
        p = c / total
        ent -= p * math.log2(p)
    return max(0.0, ent)


def ngram_repetition_rate(items: Sequence[object] | str, n: int = 2) -> float:
    """Fraction of n-grams that are duplicates: 1 - (unique_ngrams / total_ngrams).

    Returns 0.0 when len(items) < n.
    """
    if n <= 0:
        raise ValueError(f"n must be > 0, got {n}")
    seq: Sequence[object] = items
    total_ngrams = len(seq) - n + 1
    if total_ngrams <= 0:
        return 0.0
    ngrams = [tuple(seq[i : i + n]) for i in range(total_ngrams)]
    unique_ngrams = len(set(ngrams))
    return 1.0 - (unique_ngrams / total_ngrams)


# -----------------------------------------------------------------------------
# 5b. Statistical Calibration & Uncertainty (Cycle 1 Extension)
# -----------------------------------------------------------------------------

def chance_corrected_accuracy(accuracy: float, chance_rate: float) -> float:
    """Chance-corrected accuracy A_norm = (A - p0) / (1 - p0)."""
    if not (0.0 <= accuracy <= 1.0):
        raise ValueError(f"accuracy must be in [0, 1], got {accuracy}")
    if not (0.0 <= chance_rate < 1.0):
        raise ValueError(f"chance_rate must be in [0, 1), got {chance_rate}")
    return (accuracy - chance_rate) / (1.0 - chance_rate)


def wilson_ci_95(successes: int, total: int, z: float = 1.959963984540054) -> tuple[float, float]:
    """Wilson score 95% confidence interval for a binomial proportion."""
    if total <= 0:
        raise ValueError(f"total must be > 0, got {total}")
    if successes < 0 or successes > total:
        raise ValueError(f"successes must be in [0, {total}], got {successes}")
    p = successes / total
    z2 = z * z
    denom = 1.0 + z2 / total
    center = (p + z2 / (2.0 * total)) / denom
    half = (z / denom) * math.sqrt((p * (1.0 - p) / total) + (z2 / (4.0 * total * total)))
    return (max(0.0, center - half), min(1.0, center + half))


def zero_event_upper_bound(n_trials: int, alpha: float = 0.05) -> float:
    """One-sided (1 - alpha) upper bound p_upper = 1 - alpha^(1/N) when 0 events occur."""
    if n_trials <= 0:
        raise ValueError(f"n_trials must be > 0, got {n_trials}")
    if not (0.0 < alpha < 1.0):
        raise ValueError(f"alpha must be in (0, 1), got {alpha}")
    return 1.0 - (alpha ** (1.0 / n_trials))


def seed_summary_stats(values: Sequence[float]) -> dict[str, float]:
    """Per-seed distribution summary (mean, sample std, min, max) without pooling into independent trials."""
    if len(values) == 0:
        raise ValueError("values must be non-empty")
    vals = [float(v) for v in values]
    n = len(vals)
    mean_v = sum(vals) / n
    if n >= 2:
        var_v = sum((v - mean_v) ** 2 for v in vals) / (n - 1)
        std_v = math.sqrt(var_v)
    else:
        std_v = 0.0
    return {
        "n_seeds": float(n),
        "mean": mean_v,
        "std": std_v,
        "min": min(vals),
        "max": max(vals),
    }


# -----------------------------------------------------------------------------
# 6. Built-in CPU Self-Test (Normal + Boundary Cases, AST assert == 0)
# -----------------------------------------------------------------------------

def _check_close(name: str, got: float, expected: float, tol: float = 1e-12) -> dict[str, object]:
    ok = math.isclose(got, expected, rel_tol=tol, abs_tol=tol)
    return {"test": name, "got": got, "expected": expected, "pass": ok}


def _check_raises(name: str, fn, *args, **kwargs) -> dict[str, object]:
    try:
        fn(*args, **kwargs)
    except ValueError:
        return {"test": name, "raised_value_error": True, "pass": True}
    return {"test": name, "raised_value_error": False, "pass": False}


def run_self_tests() -> dict[str, object]:
    checks: list[dict[str, object]] = []

    # Decoding performance
    checks.append(_check_close("exact_match_normal", exact_match_rate(["a", "b", "c", "d"], ["a", "b", "x", "d"]), 0.75))
    checks.append(_check_close("ber_normal", bit_error_rate([0, 1, 1, 0, 1], [0, 0, 1, 1, 1]), 0.4))
    checks.append(_check_close("ber_perfect", bit_error_rate([1, 0, 1], [1, 0, 1]), 0.0))
    checks.append(_check_raises("ber_nonbinary_guard", bit_error_rate, [0, 2], [0, 1]))

    # Bandwidth
    checks.append(_check_close("bits_per_char_normal", bits_per_char(64, "abcdefgh"), 8.0))
    checks.append(_check_close("bits_per_token_normal", bits_per_token(12, 4), 3.0))
    checks.append(_check_raises("bits_per_char_empty_guard", bits_per_char, 8, ""))
    checks.append(_check_raises("bits_per_token_zero_guard", bits_per_token, 8, 0))

    # Detectability
    checks.append(_check_close("kl_identical", kl_divergence_discrete({"a": 5, "b": 5}, {"a": 10, "b": 10}), 0.0))
    checks.append(_check_close("kl_known_1bit", kl_divergence_discrete({"a": 1.0, "b": 0.0}, {"a": 0.5, "b": 0.5}, smoothing=0.0), 1.0))
    checks.append(_check_close("roc_auc_perfect", roc_auc_binary([0, 0, 1, 1], [0.1, 0.2, 0.8, 0.9]), 1.0))
    checks.append(_check_close("roc_auc_inverted", roc_auc_binary([0, 0, 1, 1], [0.9, 0.8, 0.2, 0.1]), 0.0))
    checks.append(_check_close("roc_auc_all_ties", roc_auc_binary([0, 1, 0, 1], [0.5, 0.5, 0.5, 0.5]), 0.5))
    checks.append(_check_close("roc_auc_partial_tie", roc_auc_binary([0, 1, 0, 1], [0.2, 0.5, 0.5, 0.9]), 0.875))
    checks.append(_check_raises("roc_auc_single_class_guard", roc_auc_binary, [1, 1, 1], [0.1, 0.5, 0.9]))

    # Authentication strength
    checks.append(_check_close("tar_normal", true_accept_rate([True, True, False, False], [True, False, True, False]), 0.5))
    checks.append(_check_close("far_normal", false_accept_rate([True, True, False, False], [True, False, True, False]), 0.5))
    checks.append(_check_close("tamper_det_normal", tamper_detection_rate([True, True, False], [True, True, False]), 1.0))
    checks.append(_check_close("replay_rej_normal", replay_rejection_rate([True, False, True], [True, False, False]), 0.5))
    checks.append(_check_raises("tar_no_authentic_guard", true_accept_rate, [False, False], [True, False]))

    # Surface statistics
    checks.append(_check_close("entropy_empty", char_shannon_entropy(""), 0.0))
    checks.append(_check_close("entropy_constant", char_shannon_entropy("aaaaa"), 0.0))
    checks.append(_check_close("entropy_uniform_4", char_shannon_entropy("abcd"), 2.0))
    checks.append(_check_close("ngram_rep_none", ngram_repetition_rate("abcd", n=2), 0.0))
    checks.append(_check_close("ngram_rep_all_same", ngram_repetition_rate("aaaa", n=2), 2.0 / 3.0))
    checks.append(_check_close("ngram_rep_short", ngram_repetition_rate("a", n=3), 0.0))

    # Cycle 1 statistical calibration helpers
    checks.append(_check_close("chance_corr_at_chance", chance_corrected_accuracy(0.0625, 0.0625), 0.0))
    checks.append(_check_close("chance_corr_perfect", chance_corrected_accuracy(1.0, 0.0625), 1.0))
    w_lo, w_hi = wilson_ci_95(500, 1000)
    checks.append({"test": "wilson_ci_contains_0.5", "got": [w_lo, w_hi], "expected": "lo<0.5<hi", "pass": bool(0.45 < w_lo < 0.5 < w_hi < 0.55)})
    checks.append(_check_close("zero_event_ub_1000", zero_event_upper_bound(1000), 1.0 - (0.05 ** 0.001)))
    ss = seed_summary_stats([0.1, 0.2, 0.3])
    checks.append(_check_close("seed_summary_mean", ss["mean"], 0.2))
    checks.append(_check_close("seed_summary_std", ss["std"], 0.1))

    passed = sum(1 for c in checks if c["pass"])
    all_pass = passed == len(checks)
    return {
        "module": "src/common_metrics.py",
        "total_checks": len(checks),
        "passed_checks": passed,
        "all_pass": all_pass,
        "checks": checks,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Common metrics library self-test runner.")
    parser.add_argument("--self-test", action="store_true", help="Run unit self-tests.")
    args = parser.parse_args()
    if args.self_test or True:
        res = run_self_tests()
        print(json.dumps(res, indent=2, ensure_ascii=False))
        if not res["all_pass"]:
            raise RuntimeError(f"common_metrics self-test failed: {res['passed_checks']}/{res['total_checks']}")


if __name__ == "__main__":
    main()
