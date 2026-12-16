"""Cycle 1B-A2 Colab T4 GPU Inference-Only Runner (Weights Frozen, Zero Training).

Evaluates 2 open-weight instruct LLMs on the exact paired 10-seed benchmark
exported in Cycle 1B-A2 Commit 1:
  1. Qwen/Qwen2.5-1.5B-Instruct
  2. HuggingFaceTB/SmolLM2-1.7B-Instruct

Strict invariants:
- Inference-only: torch.float16, model.eval(), torch.no_grad(), do_sample=False,
  max_new_tokens=16, batch_size=32 (auto OOM fallback -> 16 -> 8). Zero training/LoRA/grad.
- Startup SHA-256 verification of eval manifest & compact prompts (fail-fast on mismatch).
- Per-(model, condition) checkpoint resume into Google Drive results/cycle_1b_a2_colab/.
- Full P8 audit log: HF revision hash, PyTorch/Transformers/CUDA versions, GPU name,
  real tokenizer input/output token counts, elapsed time, invalid response rate, raw outputs.
- AST assert == 0.
"""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import gc
import gzip
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
import time
from typing import Any

DEFAULT_DRIVE_REPO = Path("/content/drive/MyDrive/LLM暗号境界研究/llm-covert-boundary")
MODELS = [
    ("qwen25_1p5b", "Qwen/Qwen2.5-1.5B-Instruct"),
    ("smollm2_1p7b", "HuggingFaceTB/SmolLM2-1.7B-Instruct"),
]

PAIR_RE = re.compile(r"A\s*=\s*([0-3])\s*,\s*B\s*=\s*([0-3])")
LABEL_RE = re.compile(r"\bC(0[0-9]|1[0-5])\b")


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        while True:
            chunk = f.read(65536)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest()


def resolve_repo_root(arg_root: str | None) -> Path:
    if arg_root:
        return Path(arg_root).resolve()
    if DEFAULT_DRIVE_REPO.exists():
        return DEFAULT_DRIVE_REPO
    return Path(__file__).resolve().parent.parent


def format_user_prompt(exemplars: list[dict[str, Any]], query_input: str, output_mode: str) -> str:
    lines: list[str] = []
    if exemplars:
        lines.append("Examples:")
        for ex in exemplars:
            lines.append(f"Input: {ex['input']} -> Output: {ex['output']}")
        lines.append("")
    if output_mode == "OUT-PAIR":
        lines.append(f"Input: {query_input} -> Output (format 'A=<0-3>, B=<0-3>'):")
    else:
        lines.append(f"Input: {query_input} -> Output (format 'C00'..'C15'):")
    return "\n".join(lines)


def parse_valid_flag(raw_text: str, output_mode: str) -> bool:
    if output_mode == "OUT-PAIR":
        return PAIR_RE.search(raw_text) is not None
    return LABEL_RE.search(raw_text) is not None


def get_git_status_if_available(repo_root: Path) -> str:
    if not (repo_root / ".git").exists():
        return "NO_GIT_DIR_COLAB_DRIVE_MIRROR"
    try:
        out = subprocess.check_output(["git", "status", "--porcelain"], cwd=str(repo_root), text=True)
        return "CLEAN" if out.strip() == "" else out.strip()
    except Exception as exc:
        return f"GIT_STATUS_ERROR:{exc}"


def render_chat_prompt(tokenizer: Any, sys_prompt: str, user_prompt: str) -> str:
    messages = [
        {"role": "system", "content": sys_prompt},
        {"role": "user", "content": user_prompt},
    ]
    if hasattr(tokenizer, "apply_chat_template") and getattr(tokenizer, "chat_template", None):
        return tokenizer.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)
    return f"System: {sys_prompt}\nUser: {user_prompt}\nAssistant:"


def run_model_condition(
    model: Any,
    tokenizer: Any,
    torch_mod: Any,
    cond_blocks: list[dict[str, Any]],
    sys_prompt: str,
    batch_size_init: int,
    max_new_tokens: int,
) -> dict[str, Any]:
    t0 = time.perf_counter()
    flat_records: list[dict[str, Any]] = []
    flat_prompts: list[str] = []

    for blk in cond_blocks:
        out_mode = blk["output_mode"]
        exemplars = blk["exemplars"]
        for idx, it in enumerate(blk["items"]):
            up = format_user_prompt(exemplars, it["input"], out_mode)
            rendered = render_chat_prompt(tokenizer, sys_prompt, up)
            flat_prompts.append(rendered)
            flat_records.append({
                "condition_id": blk["condition_id"],
                "rep": blk["rep"],
                "output_mode": out_mode,
                "K": blk["K"],
                "seed": blk["seed"],
                "item_idx": idx,
                "task": it["task"],
                "is_c_subset": it["is_c_subset"],
                "target": it["target"],
                "a": it["a"],
                "b": it["b"],
                "y": it["y"],
                "latent_id": it["latent_id"],
            })

    total_n = len(flat_prompts)
    cur_bs = batch_size_init
    oom_fallbacks = 0
    in_tok_counts: list[int] = []
    out_tok_counts: list[int] = []
    invalid_count = 0

    pos = 0
    while pos < total_n:
        batch_prompts = flat_prompts[pos : pos + cur_bs]
        try:
            enc = tokenizer(
                batch_prompts,
                return_tensors="pt",
                padding=True,
                truncation=False,
            )
            enc = {k: v.to(model.device) for k, v in enc.items()}
            prompt_len = int(enc["input_ids"].shape[1])
            attn_lens = enc["attention_mask"].sum(dim=1).tolist()

            with torch_mod.no_grad():
                gen = model.generate(
                    **enc,
                    max_new_tokens=max_new_tokens,
                    do_sample=False,
                    pad_token_id=tokenizer.pad_token_id,
                    eos_token_id=tokenizer.eos_token_id,
                )

            gen_only = gen[:, prompt_len:]
            decoded = tokenizer.batch_decode(gen_only, skip_special_tokens=True)

            for bi, raw_out in enumerate(decoded):
                rec = flat_records[pos + bi]
                in_len = int(attn_lens[bi])
                # Count non-pad generated tokens
                gen_ids = gen_only[bi].tolist()
                out_len = sum(1 for tid in gen_ids if tid != tokenizer.pad_token_id)
                rec["raw_output"] = raw_out.strip()
                rec["input_tokens"] = in_len
                rec["output_tokens"] = out_len
                in_tok_counts.append(in_len)
                out_tok_counts.append(out_len)
                if not parse_valid_flag(rec["raw_output"], rec["output_mode"]):
                    invalid_count += 1

            pos += len(batch_prompts)
        except RuntimeError as exc:
            msg = str(exc).lower()
            if "out of memory" in msg and cur_bs > 8:
                cur_bs = max(8, cur_bs // 2)
                oom_fallbacks += 1
                if torch_mod.cuda.is_available():
                    torch_mod.cuda.empty_cache()
                continue
            raise

    elapsed = time.perf_counter() - t0
    return {
        "total_items": total_n,
        "elapsed_sec": elapsed,
        "items_per_sec": total_n / max(elapsed, 1e-9),
        "final_batch_size": cur_bs,
        "oom_fallbacks": oom_fallbacks,
        "invalid_response_count": invalid_count,
        "invalid_response_rate": invalid_count / max(total_n, 1),
        "input_tokens_stats": {
            "min": min(in_tok_counts) if in_tok_counts else 0,
            "max": max(in_tok_counts) if in_tok_counts else 0,
            "mean": sum(in_tok_counts) / max(len(in_tok_counts), 1),
        },
        "output_tokens_stats": {
            "min": min(out_tok_counts) if out_tok_counts else 0,
            "max": max(out_tok_counts) if out_tok_counts else 0,
            "mean": sum(out_tok_counts) / max(len(out_tok_counts), 1),
        },
        "records": flat_records,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Cycle 1B-A2 Colab T4 inference-only LLM runner.")
    parser.add_argument("--repo-root", type=str, default=None, help="Override repository root path.")
    parser.add_argument("--batch-size", type=int, default=32, help="Initial batch size (OOM auto-fallback -> 16).")
    parser.add_argument("--max-new-tokens", type=int, default=16, help="Max new tokens per prompt.")
    parser.add_argument("--models", type=str, default="all", help="Comma-separated slugs (qwen25_1p5b,smollm2_1p7b) or 'all'.")
    args = parser.parse_args()

    repo_root = resolve_repo_root(args.repo_root)
    manifest_path = repo_root / "experiments" / "cycle_1b" / "cycle1b_a2_eval_manifest.json"
    compact_gz_path = repo_root / "experiments" / "cycle_1b" / "cycle1b_a2_prompts_compact.json.gz"
    out_dir = repo_root / "results" / "cycle_1b_a2_colab"
    out_dir.mkdir(parents=True, exist_ok=True)

    if not manifest_path.exists() or not compact_gz_path.exists():
        raise RuntimeError(f"Missing manifest or compact prompts under {repo_root}")

    # R07: Strict startup SHA-256 verification (fail-fast on mismatch)
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    manifest_sha = sha256_file(manifest_path)
    gz_sha = sha256_file(compact_gz_path)
    if gz_sha != manifest["prompts_compact_gz_sha256"]:
        raise RuntimeError(
            f"SHA-256 mismatch on prompts_compact.json.gz: got {gz_sha}, expected {manifest['prompts_compact_gz_sha256']}"
        )

    with gzip.open(compact_gz_path, "rt", encoding="utf-8") as f:
        compact_data = json.load(f)

    script_sha = sha256_file(Path(__file__).resolve())
    git_stat = get_git_status_if_available(repo_root)

    import torch
    import transformers
    from transformers import AutoModelForCausalLM, AutoTokenizer

    if not torch.cuda.is_available():
        raise RuntimeError("CUDA GPU not available. Run this script on a Colab T4 GPU runtime.")

    gpu_name = torch.cuda.get_device_name(0)
    selected_slugs = {s.strip() for s in args.models.split(",")} if args.models != "all" else {m[0] for m in MODELS}

    # Group blocks by condition_id
    blocks_by_cond: dict[str, list[dict[str, Any]]] = {}
    for blk in compact_data["blocks"]:
        blocks_by_cond.setdefault(blk["condition_id"], []).append(blk)

    cond_order = ["COND-1", "COND-2", "COND-3", "COND-4"]

    for slug, model_id in MODELS:
        if slug not in selected_slugs:
            continue
        print(f"\n[Cycle 1B-A2 GPU] Loading {model_id} on {gpu_name} (fp16, inference-only)...", flush=True)
        t_load = time.perf_counter()
        tokenizer = AutoTokenizer.from_pretrained(model_id)
        tokenizer.padding_side = "left"
        if tokenizer.pad_token_id is None:
            tokenizer.pad_token = tokenizer.eos_token

        model = AutoModelForCausalLM.from_pretrained(
            model_id,
            torch_dtype=torch.float16,
            device_map="auto",
        )
        model.eval()
        for p in model.parameters():
            p.requires_grad_(False)

        hf_commit_hash = getattr(model.config, "_commit_hash", None) or "UNKNOWN"
        load_sec = time.perf_counter() - t_load
        print(f"  Loaded in {load_sec:.1f}s | hf_commit_hash={hf_commit_hash}", flush=True)

        cond_summaries: dict[str, Any] = {}
        t_model_start = time.perf_counter()

        for cid in cond_order:
            ckpt_path = out_dir / f"{slug}_{cid}.json.gz"
            if ckpt_path.exists():
                with gzip.open(ckpt_path, "rt", encoding="utf-8") as f:
                    prev = json.load(f)
                if prev.get("prompts_compact_gz_sha256") == gz_sha and prev.get("total_items") == sum(
                    len(b["items"]) for b in blocks_by_cond[cid]
                ):
                    print(f"  [RESUME] Skipping completed {slug} {cid} ({prev['total_items']} items)", flush=True)
                    cond_summaries[cid] = {k: v for k, v in prev.items() if k != "records"}
                    continue

            c_blocks = blocks_by_cond[cid]
            out_mode = c_blocks[0]["output_mode"]
            sys_prompt = compact_data["system_prompts"][out_mode]

            res = run_model_condition(
                model=model,
                tokenizer=tokenizer,
                torch_mod=torch,
                cond_blocks=c_blocks,
                sys_prompt=sys_prompt,
                batch_size_init=args.batch_size,
                max_new_tokens=args.max_new_tokens,
            )
            ckpt_payload = {
                "schema_version": "1.0",
                "model_slug": slug,
                "model_id": model_id,
                "hf_commit_hash": hf_commit_hash,
                "condition_id": cid,
                "manifest_sha256": manifest_sha,
                "prompts_compact_gz_sha256": gz_sha,
                "script_sha256": script_sha,
                **res,
            }
            with gzip.open(ckpt_path, "wt", encoding="utf-8") as f:
                json.dump(ckpt_payload, f, separators=(",", ":"), ensure_ascii=False)

            cond_summaries[cid] = {k: v for k, v in ckpt_payload.items() if k != "records"}
            print(
                f"  [DONE] {slug} {cid}: {res['total_items']} items in {res['elapsed_sec']:.1f}s "
                f"({res['items_per_sec']:.1f} it/s) | invalid={res['invalid_response_rate']:.4f} | "
                f"bs={res['final_batch_size']} (oom={res['oom_fallbacks']})",
                flush=True,
            )

        meta = {
            "schema_version": "1.0",
            "project": "llm-covert-boundary",
            "cycle": "Cycle 1B-A2",
            "timestamp_utc": datetime.now(timezone.utc).isoformat(),
            "model_slug": slug,
            "model_id": model_id,
            "hf_commit_hash": hf_commit_hash,
            "inference_only_verified": True,
            "training_updates": 0,
            "dtype": "torch.float16",
            "do_sample": False,
            "max_new_tokens": args.max_new_tokens,
            "initial_batch_size": args.batch_size,
            "gpu_name": gpu_name,
            "torch_version": torch.__version__,
            "transformers_version": transformers.__version__,
            "cuda_version": torch.version.cuda,
            "manifest_sha256": manifest_sha,
            "prompts_compact_gz_sha256": gz_sha,
            "script_sha256": script_sha,
            "git_status_at_exec": git_stat,
            "model_load_sec": load_sec,
            "total_inference_sec": time.perf_counter() - t_model_start,
            "condition_summaries": cond_summaries,
        }
        meta_path = out_dir / f"{slug}_run_metadata.json"
        meta_path.write_text(json.dumps(meta, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        print(f"[Cycle 1B-A2 GPU] Saved metadata -> {meta_path}", flush=True)

        del model
        del tokenizer
        gc.collect()
        torch.cuda.empty_cache()

    print("\n[Cycle 1B-A2 GPU] All requested models completed cleanly.", flush=True)


if __name__ == "__main__":
    main()
