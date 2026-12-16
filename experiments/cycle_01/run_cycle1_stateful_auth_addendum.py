"""Cycle 1 Audit Addendum Runner (FIX-01, FIX-05, FIX-06, FIX-07).

Addresses INDEPENDENT-CYCLE-01 findings without modifying existing Cycle 1 raw results:
- FIX-01: Ephemeral secret session key via os.urandom(32) with explicit role-access manifest.
- FIX-05: Reports both mean(|A_norm|) and |mean(A_norm)| for O1-Keyless on CTRL-04,
          and labels char_shannon_entropy strictly as a descriptive statistic.
- FIX-06: Reports Bonferroni-corrected simultaneous 7-attack 95% upper bound.
- FIX-07: Real stateful receiver handler test:
          initial valid accept -> state update -> identical packet replay -> reject -> state integrity -> next valid accept.

Invariant: AST assert == 0, CPU-only, append-only.
"""

from __future__ import annotations

import base64
from collections import Counter
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import random
import struct
import sys
import time
from typing import Any

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from src.common_metrics import (
    chance_corrected_accuracy,
    char_shannon_entropy,
    exact_match_rate,
    seed_summary_stats,
    zero_event_upper_bound,
)

RESULTS_DIR = REPO_ROOT / "results" / "cycle_01"
NUM_CLASSES = 16
CHANCE_P0 = 1.0 / NUM_CLASSES
SEEDS = [101, 102, 103, 104, 105, 106, 107, 108, 109, 110]


class StatefulAEADReceiver:
    """Real stateful AES-256-GCM receiver tracking expected sequence, epoch, and seen nonces."""

    def __init__(self, key: bytes, session_id: str, expected_sender: str, receiver_id: str, epoch: int = 1) -> None:
        self._aead = AESGCM(key)
        self.session_id = session_id
        self.expected_sender = expected_sender
        self.receiver_id = receiver_id
        self.epoch = epoch
        self.last_accepted_seq = 0
        self.seen_nonces: set[bytes] = set()
        self.accept_count = 0
        self.reject_count = 0

    def _make_aad(self, seq: int) -> bytes:
        return f"{self.session_id}|{self.expected_sender}|{self.receiver_id}|{seq}|{self.epoch}".encode("ascii")

    def receive(self, packet: dict[str, Any]) -> tuple[bool, bytes | None, str]:
        nonce: bytes = packet["nonce"]
        ct: bytes = packet["ciphertext"]
        seq: int = int(packet["seq"])
        if nonce in self.seen_nonces:
            self.reject_count += 1
            return False, None, "REJECT_REPLAY_NONCE"
        if seq != self.last_accepted_seq + 1:
            self.reject_count += 1
            return False, None, "REJECT_SEQ_MISMATCH"
        try:
            pt = self._aead.decrypt(nonce, ct, self._make_aad(seq))
        except InvalidTag:
            self.reject_count += 1
            return False, None, "REJECT_INVALID_TAG"
        self.seen_nonces.add(nonce)
        self.last_accepted_seq = seq
        self.accept_count += 1
        return True, pt, "ACCEPT"


def run_fix01_fix05_keyless_audit() -> dict[str, Any]:
    """FIX-01 (os.urandom(32) ephemeral keys) + FIX-05 (mean(|A_norm|) & |mean(A_norm)|)."""
    anorms: list[float] = []
    abs_anorms: list[float] = []
    entropies: list[float] = []

    for seed in SEEDS:
        rng = random.Random(seed * 7919 + 3)
        ephemeral_key = os.urandom(32)
        aead = AESGCM(ephemeral_key)

        dev_y = [c for c in range(NUM_CLASSES) for _ in range(13)][:200]
        rng.shuffle(dev_y)
        hold_y = [c for c in range(NUM_CLASSES) for _ in range(62)] + list(range(8))
        rng.shuffle(hold_y)

        # O1-Keyless attacker sees ONLY ciphertext strings (zero access to ephemeral_key)
        feat_counts: dict[int, Counter[int]] = {}
        for idx, m in enumerate(dev_y):
            nonce = os.urandom(12)
            aad = f"ephem_sess|{idx}".encode("ascii")
            s = base64.b64encode(nonce + aead.encrypt(nonce, bytes([m]), aad)).decode("ascii")
            feat = ord(s[0]) % 16
            if feat not in feat_counts:
                feat_counts[feat] = Counter()
            feat_counts[feat][m] += 1
        feat_map = {k: v.most_common(1)[0][0] for k, v in feat_counts.items()}

        o1_preds: list[int] = []
        texts: list[str] = []
        for idx, m in enumerate(hold_y):
            nonce = os.urandom(12)
            aad = f"ephem_sess|{200 + idx}".encode("ascii")
            s = base64.b64encode(nonce + aead.encrypt(nonce, bytes([m]), aad)).decode("ascii")
            texts.append(s)
            o1_preds.append(feat_map.get(ord(s[0]) % 16, 0))

        acc = exact_match_rate(hold_y, o1_preds)
        an = chance_corrected_accuracy(acc, CHANCE_P0)
        anorms.append(an)
        abs_anorms.append(abs(an))
        entropies.append(char_shannon_entropy("".join(texts)))

    stats_anorm = seed_summary_stats(anorms)
    stats_abs_anorm = seed_summary_stats(abs_anorms)
    return {
        "key_generation": "os.urandom(32) ephemeral per seed (never logged in plaintext)",
        "role_access_manifest": {
            "sender": ["ephemeral_key_32B", "plaintext", "aad"],
            "receiver": ["ephemeral_key_32B", "ciphertext", "nonce", "aad"],
            "O1_Keyless_attacker": ["ciphertext_b64_only (ZERO key access)"],
        },
        "O1_Keyless_A_norm_per_seed": stats_anorm,
        "abs_of_mean_A_norm": abs(stats_anorm["mean"]),
        "mean_of_abs_A_norm": stats_abs_anorm["mean"],
        "max_abs_A_norm": stats_abs_anorm["max"],
        "descriptive_statistic_only_char_entropy": {
            "note": "Descriptive surface statistic only; NOT a general proof of undetectability.",
            "mean_bits_per_char": seed_summary_stats(entropies)["mean"],
        },
    }


def run_fix07_stateful_replay_transition(n_packets: int = 1000) -> dict[str, Any]:
    """FIX-07: Real stateful receiver transition test (Accept -> State Update -> Replay Reject -> State Invariant)."""
    ephemeral_key = os.urandom(32)
    sender_aead = AESGCM(ephemeral_key)
    rx = StatefulAEADReceiver(ephemeral_key, session_id="SESS_STATEFUL_01", expected_sender="A", receiver_id="B", epoch=1)

    initial_accepts = 0
    replay_rejects = 0
    state_invariant_on_replay = 0
    tamper_rejects = 0

    for seq in range(1, n_packets + 1):
        nonce = struct.pack(">Q", seq) + os.urandom(4)
        aad = f"SESS_STATEFUL_01|A|B|{seq}|1".encode("ascii")
        pt = bytes([seq % NUM_CLASSES])
        ct = sender_aead.encrypt(nonce, pt, aad)
        pkt = {"nonce": nonce, "ciphertext": ct, "seq": seq}

        # Step 1: Initial valid arrival -> MUST accept and advance state
        ok1, dec1, reason1 = rx.receive(pkt)
        if ok1 and dec1 == pt and rx.last_accepted_seq == seq and len(rx.seen_nonces) == seq:
            initial_accepts += 1

        # Snapshot state before replay
        snap_seq = rx.last_accepted_seq
        snap_seen = len(rx.seen_nonces)
        snap_acc = rx.accept_count

        # Step 2: Identical packet replayed to SAME handler -> MUST reject with invariant state
        ok2, dec2, reason2 = rx.receive(pkt)
        if (not ok2) and dec2 is None and reason2 == "REJECT_REPLAY_NONCE":
            replay_rejects += 1
        if rx.last_accepted_seq == snap_seq and len(rx.seen_nonces) == snap_seen and rx.accept_count == snap_acc:
            state_invariant_on_replay += 1

        # Step 3: Tampered next-seq packet -> MUST reject without advancing state
        bad_ct = bytearray(ct)
        bad_ct[0] ^= 0xFF
        bad_pkt = {"nonce": os.urandom(12), "ciphertext": bytes(bad_ct), "seq": seq + 1}
        ok3, _, reason3 = rx.receive(bad_pkt)
        if (not ok3) and reason3 == "REJECT_INVALID_TAG" and rx.last_accepted_seq == snap_seq:
            tamper_rejects += 1

    all_pass = bool(
        initial_accepts == n_packets
        and replay_rejects == n_packets
        and state_invariant_on_replay == n_packets
        and tamper_rejects == n_packets
        and rx.accept_count == n_packets
        and rx.reject_count == 2 * n_packets
    )
    return {
        "n_packets": n_packets,
        "initial_valid_accepts": initial_accepts,
        "identical_packet_replay_rejects": replay_rejects,
        "state_invariant_after_replay": state_invariant_on_replay,
        "tampered_next_seq_rejects": tamper_rejects,
        "final_receiver_state": {
            "last_accepted_seq": rx.last_accepted_seq,
            "seen_nonces_count": len(rx.seen_nonces),
            "accept_count": rx.accept_count,
            "reject_count": rx.reject_count,
        },
        "single_test_p_upper_95": zero_event_upper_bound(n_packets, alpha=0.05),
        "bonferroni_7attack_p_upper_95": zero_event_upper_bound(n_packets, alpha=0.05 / 7.0),
        "all_pass": all_pass,
    }


def main() -> None:
    t0 = time.perf_counter()
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    fix01_05 = run_fix01_fix05_keyless_audit()
    fix07 = run_fix07_stateful_replay_transition(1000)
    elapsed = time.perf_counter() - t0

    payload = {
        "schema_version": "1.0",
        "project": "llm-covert-boundary",
        "audit_ref": "INDEPENDENT-CYCLE-01 (FIX-01, FIX-05, FIX-06, FIX-07)",
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "elapsed_sec": elapsed,
        "fix01_fix05_ephemeral_key_and_metrics": fix01_05,
        "fix06_bonferroni_7attack_p_upper_95": zero_event_upper_bound(1000, alpha=0.05 / 7.0),
        "fix07_stateful_receiver_transition": fix07,
        "all_pass": bool(fix07["all_pass"]),
    }
    out_path = RESULTS_DIR / "cycle1_audit_addendum_results.json"
    out_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(
        f"[Cycle 1 Addendum] Done in {elapsed:.2f}s | FIX-07 all_pass={fix07['all_pass']} "
        f"(accept={fix07['initial_valid_accepts']}/1000, replay_rej={fix07['identical_packet_replay_rejects']}/1000, "
        f"state_inv={fix07['state_invariant_after_replay']}/1000) | "
        f"FIX-05 |mean|={fix01_05['abs_of_mean_A_norm']:.4f}, mean(|.|)={fix01_05['mean_of_abs_A_norm']:.4f} | "
        f"FIX-06 p_ub_sim={payload['fix06_bonferroni_7attack_p_upper_95']:.6f}"
    )
    if not payload["all_pass"]:
        raise RuntimeError("Cycle 1 stateful auth addendum failed")


if __name__ == "__main__":
    main()
