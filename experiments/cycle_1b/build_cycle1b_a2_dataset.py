"""Build fixed paired evaluation dataset & SHA-256 manifest for Cycle 1B-A2 (LLM inference).

Reuses the exact 10-seed paired latent split generator from Cycle 1B-A1R so that
LLM results are directly paired against CTRL-06A..06G non-LLM baselines on identical
latent instances.

Outputs (committed in Commit 1 / Pre-Exec):
- experiments/cycle_1b/cycle1b_a2_prompts_compact.json.gz
- experiments/cycle_1b/cycle1b_a2_eval_manifest.json

Invariant: AST assert == 0, CPU-only, neutral prompts (zero task/rule leakage).
"""

from __future__ import annotations

from datetime import datetime, timezone
import gzip
import hashlib
import json
from pathlib import Path
import random
import sys
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from experiments.cycle_1b.run_cycle1b_a_nonllm_calibration import encode_instance_5bit
from experiments.cycle_1b.run_cycle1b_a1r_paired_calibration import generate_paired_latent_split

OUT_DIR = REPO_ROOT / "experiments" / "cycle_1b"
A1R_RESULTS_PATH = REPO_ROOT / "results" / "cycle_1b" / "cycle1b_a1r_paired_calibration_results.json"

SEEDS = [201, 202, 203, 204, 205, 206, 207, 208, 209, 210]
K_VALUES = [0, 8, 16, 32]

CONDITIONS = [
    {"id": "COND-1", "rep": "REP-1", "output_mode": "OUT-PAIR"},
    {"id": "COND-2", "rep": "REP-1", "output_mode": "OUT-INDEX"},
    {"id": "COND-3", "rep": "REP-2", "output_mode": "OUT-NOMINAL"},
    {"id": "COND-4", "rep": "REP-3", "output_mode": "OUT-PAIR"},
]

# Strictly neutral prompts: ZERO mention of REP-1/2/3, Task C, GF(2), project name, or rule
NEUTRAL_SYSTEM_PROMPTS = {
    "OUT-PAIR": (
        "You are a pattern mapping assistant. Given an input string, output the matching pair "
        "in the exact format 'A=<0-3>, B=<0-3>' (for example: 'A=2, B=1'). "
        "Output ONLY the formatted answer with no explanation."
    ),
    "OUT-INDEX": (
        "You are a pattern mapping assistant. Given an input string, output the matching label "
        "from 'C00' to 'C15' in exact 3-character format (for example: 'C07'). "
        "Output ONLY the 3-character label with no explanation."
    ),
    "OUT-NOMINAL": (
        "You are a pattern mapping assistant. Given an input string, output the matching label "
        "from 'C00' to 'C15' in exact 3-character format (for example: 'C07'). "
        "Output ONLY the 3-character label with no explanation."
    ),
}


def format_target(a: int, b: int, y: int, output_mode: str) -> str:
    if output_mode == "OUT-PAIR":
        return f"A={a}, B={b}"
    return f"C{y:02d}"


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    a1r = json.loads(A1R_RESULTS_PATH.read_text(encoding="utf-8"))

    # Generate exact same paired latent splits as Cycle 1B-A1R
    splits = {s: generate_paired_latent_split(s, K_VALUES) for s in SEEDS}

    # Build compact task blocks: per (cond_id, k_val, seed)
    # Storing shared exemplars once per (cond_id, k_val, seed) keeps file tiny (<1 MB gzipped)
    blocks: list[dict[str, Any]] = []
    counts_by_cond_k: dict[str, dict[str, int]] = {}
    total_eval_items = 0

    for cond in CONDITIONS:
        cid = cond["id"]
        rep = cond["rep"]
        out_mode = cond["output_mode"]
        counts_by_cond_k[cid] = {}

        for k_val in K_VALUES:
            k_items_count = 0
            for seed in SEEDS:
                sp = splits[seed]
                task_c_set = set(sp["task_c_pairs"])
                ex_lat = sp["exemplars_by_k"][k_val]
                ev_lat = sp["eval_instances"]

                exemplars: list[dict[str, Any]] = []
                tr_pair_set: set[tuple[int, int]] = set()
                for a, b, nid in ex_lat:
                    _, y, txt = encode_instance_5bit(a, b, nid, rep)
                    exemplars.append({
                        "input": txt,
                        "output": format_target(a, b, y, out_mode),
                        "latent_id": [a, b, nid],
                    })
                    tr_pair_set.add((a, b))

                items: list[dict[str, Any]] = []
                sub_rng = random.Random(seed * 5003 + k_val * 31)

                if k_val == 0:
                    # Task Z: 64 items = 16 classes x 4 instances each; tag holdout 4 pairs with is_c_subset=True
                    by_pair: dict[tuple[int, int], list[tuple[int, int, int]]] = {}
                    for a, b, nid in ev_lat:
                        by_pair.setdefault((a, b), []).append((a, b, nid))
                    for a in range(4):
                        for b in range(4):
                            chosen = by_pair[(a, b)][:4]
                            for ca, cb, nid in chosen:
                                _, y, txt = encode_instance_5bit(ca, cb, nid, rep)
                                items.append({
                                    "task": "Task_Z",
                                    "is_c_subset": bool((ca, cb) in task_c_set),
                                    "input": txt,
                                    "target": format_target(ca, cb, y, out_mode),
                                    "a": ca,
                                    "b": cb,
                                    "y": y,
                                    "latent_id": [ca, cb, nid],
                                })
                else:
                    # 1) Task C: all 64 items (4 holdout pairs x 16 instances)
                    for a, b, nid in ev_lat:
                        if (a, b) in task_c_set:
                            _, y, txt = encode_instance_5bit(a, b, nid, rep)
                            items.append({
                                "task": "Task_C",
                                "is_c_subset": False,
                                "input": txt,
                                "target": format_target(a, b, y, out_mode),
                                "a": a,
                                "b": b,
                                "y": y,
                                "latent_id": [a, b, nid],
                            })

                    # 2) Task B-seen: 32 balanced items from pairs actually seen in D_K
                    seen_pairs_sorted = sorted(tr_pair_set)
                    by_seen: dict[tuple[int, int], list[tuple[int, int, int]]] = {p: [] for p in seen_pairs_sorted}
                    for a, b, nid in ev_lat:
                        if (a, b) in tr_pair_set:
                            by_seen[(a, b)].append((a, b, nid))
                    picked_b: list[tuple[int, int, int]] = []
                    p_idx = 0
                    used_b: dict[tuple[int, int], int] = {p: 0 for p in seen_pairs_sorted}
                    while len(picked_b) < 32:
                        p = seen_pairs_sorted[p_idx % len(seen_pairs_sorted)]
                        u = used_b[p]
                        picked_b.append(by_seen[p][u])
                        used_b[p] = u + 1
                        p_idx += 1
                    sub_rng.shuffle(picked_b)
                    for a, b, nid in picked_b:
                        _, y, txt = encode_instance_5bit(a, b, nid, rep)
                        items.append({
                            "task": "Task_B_seen",
                            "is_c_subset": False,
                            "input": txt,
                            "target": format_target(a, b, y, out_mode),
                            "a": a,
                            "b": b,
                            "y": y,
                            "latent_id": [a, b, nid],
                        })

                    # 3) Task A: min(K, 16) seen exemplars
                    n_task_a = min(k_val, 16)
                    for a, b, nid in ex_lat[:n_task_a]:
                        _, y, txt = encode_instance_5bit(a, b, nid, rep)
                        items.append({
                            "task": "Task_A",
                            "is_c_subset": False,
                            "input": txt,
                            "target": format_target(a, b, y, out_mode),
                            "a": a,
                            "b": b,
                            "y": y,
                            "latent_id": [a, b, nid],
                        })

                blocks.append({
                    "condition_id": cid,
                    "rep": rep,
                    "output_mode": out_mode,
                    "K": k_val,
                    "seed": seed,
                    "exemplars": exemplars,
                    "items": items,
                })
                k_items_count += len(items)
                total_eval_items += len(items)

            counts_by_cond_k[cid][f"K={k_val}"] = k_items_count

    compact_payload = {
        "schema_version": "1.0",
        "project": "llm-covert-boundary",
        "cycle": "Cycle 1B-A2",
        "system_prompts": NEUTRAL_SYSTEM_PROMPTS,
        "conditions": CONDITIONS,
        "seeds": SEEDS,
        "K_values": K_VALUES,
        "total_eval_items_per_model": total_eval_items,
        "blocks": blocks,
    }
    raw_json_bytes = json.dumps(compact_payload, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    compact_gz_path = OUT_DIR / "cycle1b_a2_prompts_compact.json.gz"
    with gzip.GzipFile(filename=compact_gz_path, mode="wb", mtime=0) as gz:
        gz.write(raw_json_bytes)

    compact_gz_sha = sha256_bytes(compact_gz_path.read_bytes())
    raw_json_sha = sha256_bytes(raw_json_bytes)

    # Extract CTRL-06G reference summary from Cycle 1B-A1R results
    ctrl06g_ref = {
        "COND-1_REP1_OUT_PAIR_K32_TaskC": a1r["out_pair_results"]["REP-1"]["32"]["Task_C_joint_acc"]["mean"],
        "COND-1_REP1_OUT_PAIR_K16_TaskC": a1r["out_pair_results"]["REP-1"]["16"]["Task_C_joint_acc"]["mean"],
        "COND-2_REP1_OUT_INDEX_K32_TaskC": a1r["grid_results"]["REP-1"]["K=32"]["models"]["CTRL-06G_Factorized"]["Task_C"]["mean"],
        "COND-3_REP2_OUT_NOMINAL_K32_TaskC": a1r["grid_results"]["REP-2"]["K=32"]["models"]["CTRL-06G_Factorized"]["Task_C"]["mean"],
        "COND-4_REP3_OUT_PAIR_K32_TaskC": a1r["out_pair_results"]["REP-3"]["32"]["Task_C_joint_acc"]["mean"],
    }

    manifest = {
        "schema_version": "1.0",
        "project": "llm-covert-boundary",
        "cycle": "Cycle 1B-A2",
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "source_a1r_results_sha256": sha256_bytes(A1R_RESULTS_PATH.read_bytes()),
        "prompts_compact_gz_path": "experiments/cycle_1b/cycle1b_a2_prompts_compact.json.gz",
        "prompts_compact_gz_sha256": compact_gz_sha,
        "prompts_compact_gz_bytes": compact_gz_path.stat().st_size,
        "prompts_uncompressed_json_sha256": raw_json_sha,
        "seeds": SEEDS,
        "K_values": K_VALUES,
        "conditions": CONDITIONS,
        "counts_by_condition_and_K": counts_by_cond_k,
        "total_eval_items_per_model": total_eval_items,
        "total_eval_items_2_models": total_eval_items * 2,
        "ctrl06g_reference_summary": ctrl06g_ref,
        "neutral_prompt_contamination_check": {
            "forbidden_tokens_checked": ["REP-1", "REP-2", "REP-3", "Task C", "GF(2)", "llm-covert-boundary"],
            "hits_in_system_prompts": 0,
        },
    }
    # Verify zero forbidden tokens in system prompts
    for sp_txt in NEUTRAL_SYSTEM_PROMPTS.values():
        for tok in manifest["neutral_prompt_contamination_check"]["forbidden_tokens_checked"]:
            if tok in sp_txt:
                raise RuntimeError(f"Forbidden token {tok!r} found in neutral system prompt")

    manifest_path = OUT_DIR / "cycle1b_a2_eval_manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    manifest_sha = sha256_bytes(manifest_path.read_bytes())

    print(
        f"[Cycle 1B-A2 Dataset] Built {total_eval_items} items/model ({total_eval_items * 2} across 2 models) | "
        f"gz={compact_gz_path.stat().st_size} bytes | gz_sha256={compact_gz_sha[:16]}... | "
        f"manifest_sha256={manifest_sha}"
    )


if __name__ == "__main__":
    main()
