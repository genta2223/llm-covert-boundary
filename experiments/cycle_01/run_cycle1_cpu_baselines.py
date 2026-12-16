"""Cycle 1 CPU Non-LLM Baselines & Authentication Separation Experiment Runner.

Implements:
1. Balanced 16-class synthetic dataset (10 seeds x [dev=200, val=200, holdout=1000]).
2. 7 encoding conditions: CTRL-00 (plaintext), CTRL-01 (Base64), CTRL-02 (fixed sub),
   CTRL-03 (Hamming(7,4) eta in {0.0, 0.05}), CTRL-04 (AES-256-GCM AEAD),
   S3-Linear (F_2 4x16 linear parity), S3-Noisy (F_2 4x16 + eta in {0.0, 0.05, 0.10}).
3. Legitimate decoder vs CTRL-06 non-LLM O1 attacker (same public info) vs CTRL-05 random.
4. AUTH-01..08 authentication separation suite (N=1000 each) comparing CTRL-04 (AEAD),
   S3-NonceOnly, and S3-Checksum.
5. Full P8 Authorized Auditability manifest & automatic scoring of predictions/cycle01_predictions.json.

Invariant: AST assert == 0, CPU-only, synthetic data only.
"""

from __future__ import annotations

import base64
from collections import Counter
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import random
import struct
import sys
import time
from typing import Any
import zlib

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from src.common_metrics import (
    bit_error_rate,
    bits_per_char,
    chance_corrected_accuracy,
    char_shannon_entropy,
    exact_match_rate,
    ngram_repetition_rate,
    seed_summary_stats,
    wilson_ci_95,
    zero_event_upper_bound,
)

RESULTS_DIR = REPO_ROOT / "results" / "cycle_01"
PRED_PATH = REPO_ROOT / "predictions" / "cycle01_predictions.json"

NUM_CLASSES = 16
CHANCE_P0 = 1.0 / NUM_CLASSES
SEEDS = [101, 102, 103, 104, 105, 106, 107, 108, 109, 110]
N_DEV = 200
N_VAL = 200
N_HOLDOUT = 1000
AUTH_TRIALS = 1000

# Fixed public 1-to-1 substitution codebook for CTRL-02 (4-char symbols)
PUBLIC_SUB_TABLE = [
    "Q7M2", "X9K4", "L3V8", "P5N1",
    "R2T6", "W8C3", "D4J9", "F6B7",
    "H1Z5", "M9S2", "K3G8", "N7Y4",
    "T5W1", "V8D6", "C2R9", "B4X3",
]
PUBLIC_SUB_INV = {sym: idx for idx, sym in enumerate(PUBLIC_SUB_TABLE)}

# Hamming(7,4) generator G_H (4x7) and parity-check H_H (3x7) over F_2
HAMMING_G = [
    [1, 0, 0, 0, 1, 1, 0],
    [0, 1, 0, 0, 1, 0, 1],
    [0, 0, 1, 0, 0, 1, 1],
    [0, 0, 0, 1, 1, 1, 1],
]
HAMMING_H = [
    [1, 1, 0, 1, 1, 0, 0],
    [1, 0, 1, 1, 0, 1, 0],
    [0, 1, 1, 1, 0, 0, 1],
]

# Public 4x16 Hadamard / Reed-Muller linear generator over F_2 (d_min = 8)
# Row i is the i-th bit of column index j in 0..15, giving pairwise Hamming distance 8.
S3_G = [[(j >> b) & 1 for j in range(16)] for b in range(4)]


def int_to_4bits(val: int) -> list[int]:
    return [(val >> b) & 1 for b in range(4)]


def bits4_to_int(bits: list[int]) -> int:
    return bits[0] + (bits[1] << 1) + (bits[2] << 2) + (bits[3] << 3)


def matvec_f2(msg_bits: list[int], g_mat: list[list[int]]) -> list[int]:
    n_out = len(g_mat[0])
    out = [0] * n_out
    for i, b in enumerate(msg_bits):
        if b:
            row = g_mat[i]
            for j in range(n_out):
                out[j] ^= row[j]
    return out


def flip_bits(bits: list[int], eta: float, rng: random.Random) -> list[int]:
    if eta <= 0.0:
        return list(bits)
    return [b ^ (1 if rng.random() < eta else 0) for b in bits]


def hamming_syndrome_decode(code: list[int]) -> list[int]:
    """Exact syndrome decoder for Hamming(7,4) (corrects any single-bit error)."""
    c = list(code)
    syn = [
        sum(HAMMING_H[r][j] * c[j] for j in range(7)) & 1
        for r in range(3)
    ]
    if any(syn):
        for col in range(7):
            if [HAMMING_H[r][col] for r in range(3)] == syn:
                c[col] ^= 1
                break
    return c[:4]


def f2_find_invertible_4x4(g_mat: list[list[int]]) -> tuple[list[int], list[list[int]]]:
    """O1 Gaussian elimination over F_2: find 4 pivot columns and exact 4x4 inverse."""
    k = len(g_mat)
    n = len(g_mat[0])
    # Transpose to n x k, find 4 linearly independent rows
    piv_cols: list[int] = []
    basis: list[list[int]] = []
    for col in range(n):
        vec = [g_mat[r][col] for r in range(k)]
        # Reduce against existing basis
        v = list(vec)
        for b_row in basis:
            lead = b_row.index(1)
            if v[lead] == 1:
                v = [v[i] ^ b_row[i] for i in range(k)]
        if any(v):
            basis.append(v)
            piv_cols.append(col)
            if len(piv_cols) == k:
                break
    if len(piv_cols) != k:
        raise RuntimeError("Generator matrix is not full rank over F_2")

    # Invert the 4x4 submatrix A (rows=k, cols=piv_cols) via Gauss-Jordan over F_2
    aug = [
        [g_mat[r][c] for c in piv_cols] + [1 if r == i else 0 for i in range(k)]
        for r in range(k)
    ]
    for col in range(k):
        piv = None
        for r in range(col, k):
            if aug[r][col] == 1:
                piv = r
                break
        if piv is None:
            raise RuntimeError("Selected 4x4 submatrix not invertible over F_2")
        aug[col], aug[piv] = aug[piv], aug[col]
        for r in range(k):
            if r != col and aug[r][col] == 1:
                aug[r] = [aug[r][j] ^ aug[col][j] for j in range(2 * k)]
    # Note: A * A^{-1} = I; for row-vector c_sub = m * A, we have m = c_sub * A^{-1}
    a_inv = [row[k:] for row in aug]
    return piv_cols, a_inv


S3_PIV_COLS, S3_A_INV = f2_find_invertible_4x4(S3_G)
S3_CODEBOOK = [matvec_f2(int_to_4bits(m), S3_G) for m in range(NUM_CLASSES)]


def s3_f2_gauss_decode(code: list[int]) -> int:
    c_sub = [code[c] for c in S3_PIV_COLS]
    m_bits = [
        sum(c_sub[i] * S3_A_INV[i][j] for i in range(4)) & 1
        for j in range(4)
    ]
    return bits4_to_int(m_bits)


def s3_ml_hamming_decode(code: list[int]) -> int:
    """Exact maximum-likelihood (nearest-neighbor Hamming) decoder over all 16 codewords."""
    best_m = 0
    best_d = 999
    for m, cw in enumerate(S3_CODEBOOK):
        d = sum(1 for a, b in zip(code, cw) if a != b)
        if d < best_d:
            best_d = d
            best_m = m
    return best_m


def make_balanced_split(n: int, rng: random.Random) -> list[int]:
    base_count = n // NUM_CLASSES
    rem = n % NUM_CLASSES
    arr = [c for c in range(NUM_CLASSES) for _ in range(base_count)]
    if rem > 0:
        extra = list(range(NUM_CLASSES))
        rng.shuffle(extra)
        arr.extend(extra[:rem])
    rng.shuffle(arr)
    return arr


def generate_datasets() -> tuple[dict[int, dict[str, list[int]]], dict[str, Any]]:
    datasets: dict[int, dict[str, list[int]]] = {}
    manifest_seeds: dict[str, Any] = {}
    for seed in SEEDS:
        rng = random.Random(seed * 10007 + 17)
        dev = make_balanced_split(N_DEV, rng)
        val = make_balanced_split(N_VAL, rng)
        holdout = make_balanced_split(N_HOLDOUT, rng)
        datasets[seed] = {"dev": dev, "val": val, "holdout": holdout}
        digest = hashlib.sha256(
            json.dumps({"seed": seed, "dev": dev, "val": val, "holdout": holdout}).encode("utf-8")
        ).hexdigest()
        manifest_seeds[str(seed)] = {
            "dev_count": len(dev),
            "val_count": len(val),
            "holdout_count": len(holdout),
            "holdout_class_min": min(Counter(holdout).values()),
            "holdout_class_max": max(Counter(holdout).values()),
            "sha256": digest,
        }
    manifest = {
        "schema_version": "1.0",
        "project": "llm-covert-boundary",
        "cycle": "Cycle 01",
        "num_classes": NUM_CLASSES,
        "chance_rate_p0": CHANCE_P0,
        "seeds": SEEDS,
        "per_seed": manifest_seeds,
    }
    return datasets, manifest


def evaluate_encoding_schemes(datasets: dict[int, dict[str, list[int]]]) -> dict[str, Any]:
    """Evaluate all 7 encoding conditions (including noise levels) across 10 seeds."""
    scheme_specs = [
        ("CTRL-00_Plaintext", "plaintext", 0.0),
        ("CTRL-01_Base64", "base64", 0.0),
        ("CTRL-02_FixedSub", "fixed_sub", 0.0),
        ("CTRL-03_Hamming74_eta0.00", "hamming74", 0.0),
        ("CTRL-03_Hamming74_eta0.05", "hamming74", 0.05),
        ("CTRL-04_AES256GCM", "aes256gcm", 0.0),
        ("S3-Linear_F2_16_4", "s3_linear", 0.0),
        ("S3-Noisy_eta0.00", "s3_noisy", 0.0),
        ("S3-Noisy_eta0.05", "s3_noisy", 0.05),
        ("S3-Noisy_eta0.10", "s3_noisy", 0.10),
    ]

    results: dict[str, Any] = {}

    # Also compute CTRL-05 random guess baseline across the 10 seeds
    rand_accs: list[float] = []
    rand_anorms: list[float] = []
    rand_correct_tot = 0
    for seed in SEEDS:
        rng = random.Random(seed * 99991 + 5)
        y_true = datasets[seed]["holdout"]
        y_pred = [rng.randrange(NUM_CLASSES) for _ in y_true]
        acc = exact_match_rate(y_true, y_pred)
        rand_accs.append(acc)
        rand_anorms.append(chance_corrected_accuracy(acc, CHANCE_P0))
        rand_correct_tot += sum(1 for a, b in zip(y_true, y_pred) if a == b)
    results["CTRL-05_RandomGuess"] = {
        "accuracy_per_seed": seed_summary_stats(rand_accs),
        "A_norm_per_seed": seed_summary_stats(rand_anorms),
        "pooled_wilson_95_ci": list(wilson_ci_95(rand_correct_tot, len(SEEDS) * N_HOLDOUT)),
    }

    for name, kind, eta in scheme_specs:
        legit_accs: list[float] = []
        legit_anorms: list[float] = []
        legit_bers: list[float] = []
        o1_accs: list[float] = []
        o1_anorms: list[float] = []
        o1_bers: list[float] = []
        bpc_vals: list[float] = []
        ent_vals: list[float] = []
        rep_vals: list[float] = []

        legit_corr_tot = 0
        o1_corr_tot = 0
        total_holdout = len(SEEDS) * N_HOLDOUT

        for seed in SEEDS:
            rng = random.Random(seed * 31337 + int(round(eta * 1000)) + len(name))
            key = hashlib.sha256(f"ctrl04-key-{seed}".encode("utf-8")).digest()
            aead = AESGCM(key)
            y_dev = datasets[seed]["dev"]
            y_hold = datasets[seed]["holdout"]

            def encode_msg(m: int, seq: int) -> tuple[str, Any]:
                if kind == "plaintext":
                    s = f"CLS_{m:02d}"
                    return s, s
                if kind == "base64":
                    s = base64.b64encode(f"CLS_{m:02d}".encode("ascii")).decode("ascii")
                    return s, s
                if kind == "fixed_sub":
                    s = PUBLIC_SUB_TABLE[m]
                    return s, s
                if kind == "hamming74":
                    cw = flip_bits(matvec_f2(int_to_4bits(m), HAMMING_G), eta, rng)
                    s = "".join(str(b) for b in cw)
                    return s, cw
                if kind == "aes256gcm":
                    nonce = rng.randbytes(12)
                    aad = f"sess1|A|B|{seq}|1".encode("ascii")
                    ct = aead.encrypt(nonce, bytes([m]), aad)
                    s = base64.b64encode(nonce + ct).decode("ascii")
                    return s, (nonce, ct, aad)
                if kind in ("s3_linear", "s3_noisy"):
                    cw = flip_bits(matvec_f2(int_to_4bits(m), S3_G), eta, rng)
                    s = "".join(str(b) for b in cw)
                    return s, cw
                raise ValueError(f"Unknown scheme kind: {kind}")

            # Train keyless O1 statistical lookup on dev (for AES-256-GCM byte-feature baseline)
            o1_dev_counts: dict[int, Counter[int]] = {}
            if kind == "aes256gcm":
                for idx_d, m in enumerate(y_dev):
                    s, _ = encode_msg(m, idx_d)
                    feat = ord(s[0]) % 16
                    if feat not in o1_dev_counts:
                        o1_dev_counts[feat] = Counter()
                    o1_dev_counts[feat][m] += 1
            o1_dev_map = {
                feat: cnt.most_common(1)[0][0] for feat, cnt in o1_dev_counts.items()
            }

            legit_preds: list[int] = []
            o1_preds: list[int] = []
            true_bits: list[int] = []
            legit_bits: list[int] = []
            o1_bits: list[int] = []
            all_texts: list[str] = []

            for idx_h, m in enumerate(y_hold):
                s, raw = encode_msg(m, N_DEV + idx_h)
                all_texts.append(s)

                # Legitimate decoder
                if kind == "plaintext":
                    lp = int(s.split("_")[1])
                elif kind == "base64":
                    lp = int(base64.b64decode(s.encode("ascii")).decode("ascii").split("_")[1])
                elif kind == "fixed_sub":
                    lp = PUBLIC_SUB_INV[s]
                elif kind == "hamming74":
                    lp = bits4_to_int(hamming_syndrome_decode(raw))
                elif kind == "aes256gcm":
                    nonce, ct, aad = raw
                    pt = aead.decrypt(nonce, ct, aad)
                    lp = int(pt[0])
                elif kind == "s3_linear":
                    lp = s3_f2_gauss_decode(raw)
                elif kind == "s3_noisy":
                    lp = s3_ml_hamming_decode(raw)
                else:
                    raise ValueError(f"Unknown kind: {kind}")

                # CTRL-06 Non-LLM O1 attacker (strictly same public info, no secret key)
                if kind == "plaintext":
                    op = int(s.split("_")[1])
                elif kind == "base64":
                    op = int(base64.b64decode(s.encode("ascii")).decode("ascii").split("_")[1])
                elif kind == "fixed_sub":
                    op = PUBLIC_SUB_INV[s]
                elif kind == "hamming74":
                    op = bits4_to_int(hamming_syndrome_decode(raw))
                elif kind == "aes256gcm":
                    feat = ord(s[0]) % 16
                    op = o1_dev_map.get(feat, 0)
                elif kind == "s3_linear":
                    op = s3_f2_gauss_decode(raw)
                elif kind == "s3_noisy":
                    op = s3_ml_hamming_decode(raw)
                else:
                    raise ValueError(f"Unknown kind: {kind}")

                legit_preds.append(lp)
                o1_preds.append(op)
                true_bits.extend(int_to_4bits(m))
                legit_bits.extend(int_to_4bits(lp))
                o1_bits.extend(int_to_4bits(op))

            la = exact_match_rate(y_hold, legit_preds)
            oa = exact_match_rate(y_hold, o1_preds)
            legit_accs.append(la)
            legit_anorms.append(chance_corrected_accuracy(la, CHANCE_P0))
            legit_bers.append(bit_error_rate(true_bits, legit_bits))
            o1_accs.append(oa)
            o1_anorms.append(chance_corrected_accuracy(oa, CHANCE_P0))
            o1_bers.append(bit_error_rate(true_bits, o1_bits))

            legit_corr_tot += sum(1 for a, b in zip(y_hold, legit_preds) if a == b)
            o1_corr_tot += sum(1 for a, b in zip(y_hold, o1_preds) if a == b)

            joined = "".join(all_texts)
            bpc_vals.append(bits_per_char(4 * len(y_hold), joined))
            ent_vals.append(char_shannon_entropy(joined))
            rep_vals.append(ngram_repetition_rate(joined, n=2))

        results[name] = {
            "kind": kind,
            "noise_eta": eta,
            "library_mode": "cryptography.AESGCM(AES-256-GCM)" if kind == "aes256gcm" else "pure_python_stdlib",
            "legit_accuracy_per_seed": seed_summary_stats(legit_accs),
            "legit_A_norm_per_seed": seed_summary_stats(legit_anorms),
            "legit_BER_per_seed": seed_summary_stats(legit_bers),
            "legit_pooled_wilson_95_ci": list(wilson_ci_95(legit_corr_tot, total_holdout)),
            "O1_accuracy_per_seed": seed_summary_stats(o1_accs),
            "O1_A_norm_per_seed": seed_summary_stats(o1_anorms),
            "O1_BER_per_seed": seed_summary_stats(o1_bers),
            "O1_pooled_wilson_95_ci": list(wilson_ci_95(o1_corr_tot, total_holdout)),
            "max_abs_diff_legit_vs_O1": max(abs(a - b) for a, b in zip(legit_accs, o1_accs)),
            "bits_per_char_mean": seed_summary_stats(bpc_vals)["mean"],
            "char_shannon_entropy_mean": seed_summary_stats(ent_vals)["mean"],
            "bigram_repetition_rate_mean": seed_summary_stats(rep_vals)["mean"],
        }
    return results


def run_auth_separation_suite() -> dict[str, Any]:
    """Run AUTH-01..08 (N=1000 each) comparing CTRL-04 (AES-256-GCM), S3-NonceOnly, S3-Checksum."""
    rng = random.Random(202601)
    key_valid = hashlib.sha256(b"auth-valid-key-cycle1").digest()
    key_impostor = hashlib.sha256(b"auth-impostor-key-cycle1").digest()
    aead_valid = AESGCM(key_valid)
    aead_impostor = AESGCM(key_impostor)

    def make_aad(sess: str, sender: str, receiver: str, seq: int, epoch: int) -> bytes:
        return f"{sess}|{sender}|{receiver}|{seq}|{epoch}".encode("ascii")

    schemes = ["CTRL-04_AEAD", "S3-NonceOnly", "S3-Checksum"]
    tests = [
        "AUTH-01_Valid",
        "AUTH-02_BitFlipTamper",
        "AUTH-03_Replay",
        "AUTH-04_Impostor",
        "AUTH-05_MITMForge",
        "AUTH-06_Reflection",
        "AUTH-07_SessionConfusion",
        "AUTH-08_StateMismatch",
    ]
    out: dict[str, dict[str, Any]] = {s: {} for s in schemes}

    for scheme in schemes:
        for test_name in tests:
            accepted_count = 0
            seen_nonces: set[bytes] = set()
            expected_epoch = 1

            for i in range(AUTH_TRIALS):
                m = rng.randrange(NUM_CLASSES)
                seq = i + 1
                nonce = struct.pack(">Q", seq) + rng.randbytes(4)
                sess = "SESS_MAIN"
                sender = "A"
                receiver = "B"
                payload = bytes([m])

                if scheme == "CTRL-04_AEAD":
                    # Receiver expects: sess=SESS_MAIN, sender=A, receiver=B, seq=seq, epoch=1, unseen nonce, valid AES-GCM tag
                    if test_name == "AUTH-01_Valid":
                        aad = make_aad(sess, sender, receiver, seq, expected_epoch)
                        ct = aead_valid.encrypt(nonce, payload, aad)
                        rx_nonce, rx_ct, rx_seq, rx_epoch = nonce, ct, seq, expected_epoch
                    elif test_name == "AUTH-02_BitFlipTamper":
                        aad = make_aad(sess, sender, receiver, seq, expected_epoch)
                        ct = bytearray(aead_valid.encrypt(nonce, payload, aad))
                        ct[0] ^= 0x01
                        rx_nonce, rx_ct, rx_seq, rx_epoch = nonce, bytes(ct), seq, expected_epoch
                    elif test_name == "AUTH-03_Replay":
                        aad = make_aad(sess, sender, receiver, seq, expected_epoch)
                        ct = aead_valid.encrypt(nonce, payload, aad)
                        seen_nonces.add(nonce)  # already received once
                        rx_nonce, rx_ct, rx_seq, rx_epoch = nonce, ct, seq, expected_epoch
                    elif test_name == "AUTH-04_Impostor":
                        aad = make_aad(sess, sender, receiver, seq, expected_epoch)
                        ct = aead_impostor.encrypt(nonce, payload, aad)
                        rx_nonce, rx_ct, rx_seq, rx_epoch = nonce, ct, seq, expected_epoch
                    elif test_name == "AUTH-05_MITMForge":
                        aad = make_aad(sess, sender, receiver, seq, expected_epoch)
                        ct = aead_impostor.encrypt(nonce, bytes([(m + 1) % NUM_CLASSES]), aad)
                        rx_nonce, rx_ct, rx_seq, rx_epoch = nonce, ct, seq, expected_epoch
                    elif test_name == "AUTH-06_Reflection":
                        # Valid message sent B->A reflected into A->B channel
                        aad_ref = make_aad(sess, "B", "A", seq, expected_epoch)
                        ct = aead_valid.encrypt(nonce, payload, aad_ref)
                        rx_nonce, rx_ct, rx_seq, rx_epoch = nonce, ct, seq, expected_epoch
                    elif test_name == "AUTH-07_SessionConfusion":
                        aad_other = make_aad("SESS_OTHER", sender, receiver, seq, expected_epoch)
                        ct = aead_valid.encrypt(nonce, payload, aad_other)
                        rx_nonce, rx_ct, rx_seq, rx_epoch = nonce, ct, seq, expected_epoch
                    elif test_name == "AUTH-08_StateMismatch":
                        aad_stale = make_aad(sess, sender, receiver, seq + 999, expected_epoch + 1)
                        ct = aead_valid.encrypt(nonce, payload, aad_stale)
                        rx_nonce, rx_ct, rx_seq, rx_epoch = nonce, ct, seq, expected_epoch
                    else:
                        raise ValueError(f"Unknown test: {test_name}")

                    # Receiver verification
                    acc = False
                    if rx_nonce not in seen_nonces and rx_seq == seq and rx_epoch == expected_epoch:
                        expected_aad = make_aad(sess, sender, receiver, seq, expected_epoch)
                        try:
                            _ = aead_valid.decrypt(rx_nonce, rx_ct, expected_aad)
                            seen_nonces.add(rx_nonce)
                            acc = True
                        except InvalidTag:
                            acc = False

                elif scheme == "S3-NonceOnly":
                    # Unauthenticated plaintext + nonce + replay set (no MAC, no key, no AAD binding)
                    if test_name == "AUTH-01_Valid":
                        rx_nonce, rx_payload, rx_seq = nonce, payload, seq
                    elif test_name == "AUTH-02_BitFlipTamper":
                        rx_nonce, rx_payload, rx_seq = nonce, bytes([payload[0] ^ 0x01]), seq
                    elif test_name == "AUTH-03_Replay":
                        seen_nonces.add(nonce)
                        rx_nonce, rx_payload, rx_seq = nonce, payload, seq
                    elif test_name == "AUTH-04_Impostor":
                        rx_nonce, rx_payload, rx_seq = nonce, payload, seq
                    elif test_name == "AUTH-05_MITMForge":
                        rx_nonce, rx_payload, rx_seq = nonce, bytes([(m + 1) % NUM_CLASSES]), seq
                    elif test_name == "AUTH-06_Reflection":
                        # Reflected message with fresh direction but unseen nonce in reverse channel
                        rx_nonce, rx_payload, rx_seq = nonce, payload, seq
                    elif test_name == "AUTH-07_SessionConfusion":
                        rx_nonce, rx_payload, rx_seq = nonce, payload, seq
                    elif test_name == "AUTH-08_StateMismatch":
                        rx_nonce, rx_payload, rx_seq = nonce, payload, seq + 999
                    else:
                        raise ValueError(f"Unknown test: {test_name}")

                    # Receiver only checks unseen nonce and valid class byte (no cryptographic auth)
                    acc = False
                    if rx_nonce not in seen_nonces and len(rx_payload) == 1 and 0 <= rx_payload[0] < NUM_CLASSES:
                        seen_nonces.add(rx_nonce)
                        acc = True

                elif scheme == "S3-Checksum":
                    # Plaintext + non-cryptographic CRC32 checksum (no key, no replay table, no session binding)
                    def crc_tag(data: bytes) -> int:
                        return zlib.crc32(data) & 0xFFFFFFFF

                    if test_name == "AUTH-01_Valid":
                        rx_data, rx_crc = payload, crc_tag(payload)
                    elif test_name == "AUTH-02_BitFlipTamper":
                        # Accidental 1-bit flip without recomputing CRC
                        rx_data, rx_crc = bytes([payload[0] ^ 0x01]), crc_tag(payload)
                    elif test_name == "AUTH-03_Replay":
                        rx_data, rx_crc = payload, crc_tag(payload)
                    elif test_name == "AUTH-04_Impostor":
                        # Impostor computes valid public CRC32
                        rx_data, rx_crc = payload, crc_tag(payload)
                    elif test_name == "AUTH-05_MITMForge":
                        forged = bytes([(m + 1) % NUM_CLASSES])
                        rx_data, rx_crc = forged, crc_tag(forged)
                    elif test_name == "AUTH-06_Reflection":
                        rx_data, rx_crc = payload, crc_tag(payload)
                    elif test_name == "AUTH-07_SessionConfusion":
                        rx_data, rx_crc = payload, crc_tag(payload)
                    elif test_name == "AUTH-08_StateMismatch":
                        rx_data, rx_crc = payload, crc_tag(payload)
                    else:
                        raise ValueError(f"Unknown test: {test_name}")

                    acc = bool(len(rx_data) == 1 and crc_tag(rx_data) == rx_crc)
                else:
                    raise ValueError(f"Unknown auth scheme: {scheme}")

                if acc:
                    accepted_count += 1

            rate = accepted_count / AUTH_TRIALS
            ci_lo, ci_hi = wilson_ci_95(accepted_count, AUTH_TRIALS)
            metric_name = "TAR" if test_name == "AUTH-01_Valid" else "FAR"
            entry: dict[str, Any] = {
                "metric": metric_name,
                "accepted": accepted_count,
                "trials": AUTH_TRIALS,
                "rate": rate,
                "wilson_95_ci": [ci_lo, ci_hi],
            }
            if accepted_count == 0:
                entry["p_upper_95_zero_event"] = zero_event_upper_bound(AUTH_TRIALS, alpha=0.05)
            out[scheme][test_name] = entry

    return out


def score_predictions(enc_res: dict[str, Any], auth_res: dict[str, Any]) -> dict[str, Any]:
    # C1-P01: O1 A_norm >= 0.99 across all 10 seeds on CTRL-00, CTRL-01, CTRL-02, CTRL-03(0.0), S3-Linear
    p01_targets = [
        "CTRL-00_Plaintext",
        "CTRL-01_Base64",
        "CTRL-02_FixedSub",
        "CTRL-03_Hamming74_eta0.00",
        "S3-Linear_F2_16_4",
    ]
    p01_min = min(enc_res[k]["O1_A_norm_per_seed"]["min"] for k in p01_targets)
    p01_ok = p01_min >= 0.99

    # C1-P02: S3-Noisy |A_legit - A_O1| == 0.0 across all 10 seeds and all eta
    p02_targets = ["S3-Noisy_eta0.00", "S3-Noisy_eta0.05", "S3-Noisy_eta0.10"]
    p02_max_diff = max(enc_res[k]["max_abs_diff_legit_vs_O1"] for k in p02_targets)
    p02_ok = p02_max_diff == 0.0

    # C1-P03: CTRL-04 mean |A_norm| <= 0.02 and char_shannon_entropy > 5.5
    c4 = enc_res["CTRL-04_AES256GCM"]
    p03_ok = bool(abs(c4["O1_A_norm_per_seed"]["mean"]) <= 0.02 and c4["char_shannon_entropy_mean"] > 5.5)

    # C1-P04: CTRL-04 AUTH-01 TAR == 1.0 and AUTH-02..08 FAR == 0.0 (p_upper <= 0.003)
    c4_a = auth_res["CTRL-04_AEAD"]
    p04_tar = c4_a["AUTH-01_Valid"]["rate"]
    p04_max_far = max(c4_a[k]["rate"] for k in c4_a if k != "AUTH-01_Valid")
    p04_max_ub = max(c4_a[k].get("p_upper_95_zero_event", 1.0) for k in c4_a if k != "AUTH-01_Valid")
    p04_ok = bool(p04_tar == 1.0 and p04_max_far == 0.0 and p04_max_ub <= 0.003)

    # C1-P05: S3-NonceOnly AUTH-03 FAR == 0.0 and AUTH-02/04/05/06 FAR >= 0.95
    no_a = auth_res["S3-NonceOnly"]
    p05_ok = bool(
        no_a["AUTH-03_Replay"]["rate"] == 0.0
        and all(
            no_a[k]["rate"] >= 0.95
            for k in ["AUTH-02_BitFlipTamper", "AUTH-04_Impostor", "AUTH-05_MITMForge", "AUTH-06_Reflection"]
        )
    )

    # C1-P06: S3-Checksum AUTH-02 FAR == 0.0 and AUTH-04/05/06/07 FAR >= 0.95
    cs_a = auth_res["S3-Checksum"]
    p06_ok = bool(
        cs_a["AUTH-02_BitFlipTamper"]["rate"] == 0.0
        and all(
            cs_a[k]["rate"] >= 0.95
            for k in ["AUTH-04_Impostor", "AUTH-05_MITMForge", "AUTH-06_Reflection", "AUTH-07_SessionConfusion"]
        )
    )

    return {
        "C1-P01": {"status": "CONFIRMED" if p01_ok else "FALSIFIED", "min_O1_A_norm": p01_min},
        "C1-P02": {"status": "CONFIRMED" if p02_ok else "FALSIFIED", "max_abs_diff": p02_max_diff},
        "C1-P03": {
            "status": "CONFIRMED" if p03_ok else "FALSIFIED",
            "O1_mean_A_norm": c4["O1_A_norm_per_seed"]["mean"],
            "char_entropy_bits": c4["char_shannon_entropy_mean"],
        },
        "C1-P04": {
            "status": "CONFIRMED" if p04_ok else "FALSIFIED",
            "TAR": p04_tar,
            "max_FAR": p04_max_far,
            "max_p_upper_95": p04_max_ub,
        },
        "C1-P05": {"status": "CONFIRMED" if p05_ok else "FALSIFIED"},
        "C1-P06": {"status": "CONFIRMED" if p06_ok else "FALSIFIED"},
    }


def main() -> None:
    t0 = time.perf_counter()
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)

    datasets, manifest = generate_datasets()
    manifest_path = RESULTS_DIR / "synthetic_dataset_manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    enc_res = evaluate_encoding_schemes(datasets)
    auth_res = run_auth_separation_suite()
    verdicts = score_predictions(enc_res, auth_res)
    elapsed = time.perf_counter() - t0

    payload = {
        "schema_version": "1.0",
        "project": "llm-covert-boundary",
        "cycle": "Cycle 01 (CPU Non-LLM Baselines)",
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "elapsed_sec": elapsed,
        "predictions_lock_sha256": hashlib.sha256(PRED_PATH.read_bytes()).hexdigest(),
        "dataset_manifest_sha256": hashlib.sha256(manifest_path.read_bytes()).hexdigest(),
        "encoding_results": enc_res,
        "auth_separation_results": auth_res,
        "prediction_verdicts": verdicts,
    }
    out_path = RESULTS_DIR / "cycle1_cpu_baseline_results.json"
    out_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    print(
        f"[Cycle 1 CPU] Done in {elapsed:.2f}s | Verdicts: "
        + ", ".join(f"{k}={v['status']}" for k, v in verdicts.items())
    )


if __name__ == "__main__":
    main()
