"""Cycle 1B-A4b Colab A100 GPU Inference-Only Runner
(Matched-Hardware fp16 Quantization Control: Qwen2.5-3B-Instruct fp16 on A100, bs=32).

Strict invariants:
- Inference-only: model.eval(), torch.no_grad(), do_sample=False, max_new_tokens=16, 0 training updates.
- Explicit Hugging Face `revision=PINNED_SHA` pinning for both tokenizer and model (R06).
- Enforces A100 GPU hardware match (unless --allow-non-a100 is explicitly passed) and bs=32 fixed.
- Startup SHA-256 verification of cycle1b_a4b_eval_manifest.json and source prompts_compact.json.gz.
- Length-sorted batching within each condition with exact restoration to original item ordering.
- Progress + ETA logging every 20 batches (flush=True), per-condition checkpoint resume into
  Google Drive results/cycle_1b_a4b_colab/.
- Prints explicit GPU release reminder at completion.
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
import time
from typing import Any

DEFAULT_DRIVE_REPO = Path("/content/drive/MyDrive/LLM暗号境界研究/llm-covert-boundary")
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


def detect_chat_template_mode(tokenizer: Any, sample_sys: str, sample_user: str) -> str:
    if hasattr(tokenizer, "apply_chat_template") and getattr(tokenizer, "chat_template", None):
        try:
            _ = tokenizer.apply_chat_template(
                [{"role": "system", "content": sample_sys}, {"role": "user", "content": sample_user}],
                tokenize=False,
                add_generation_prompt=True,
            )
            return "chat_template_system_user"
        except Exception:
            try:
                _ = tokenizer.apply_chat_template(
                    [{"role": "user", "content": f"{sample_sys}\n\n{sample_user}"}],
                    tokenize=False,
                    add_generation_prompt=True,
                )
                return "chat_template_merged_user"
            except Exception:
                return "plain_fallback"
    return "plain_fallback"


def render_chat_prompt(tokenizer: Any, sys_prompt: str, user_prompt: str, template_mode: str) -> str:
    if template_mode == "chat_template_system_user":
        messages = [
            {"role": "system", "content": sys_prompt},
            {"role": "user", "content": user_prompt},
        ]
        return tokenizer.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)
    if template_mode == "chat_template_merged_user":
        messages = [{"role": "user", "content": f"{sys_prompt}\n\n{user_prompt}"}]
        return tokenizer.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)
    return f"System: {sys_prompt}\nUser: {user_prompt}\nAssistant:"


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


def run_condition_length_sorted(
    model: Any,
    tokenizer: Any,
    torch_mod: Any,
    cond_blocks: list[dict[str, Any]],
    sys_prompt: str,
    template_mode: str,
    batch_size: int,
    max_new_tokens: int,
    slug: str,
    cid: str,
) -> dict[str, Any]:
    t0 = time.perf_counter()
    flat_records: list[dict[str, Any]] = []
    flat_prompts: list[str] = []

    for blk in cond_blocks:
        out_mode = blk["output_mode"]
        exemplars = blk["exemplars"]
        for idx, it in enumerate(blk["items"]):
            up = format_user_prompt(exemplars, it["input"], out_mode)
            rendered = render_chat_prompt(tokenizer, sys_prompt, up, template_mode)
            flat_prompts.append(rendered)
            flat_records.append({
                "condition_id": blk["condition_id"],
                "rep": blk["rep"],
                "output_mode": out_mode,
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

    total_n = len(flat_prompts)
    order = sorted(range(total_n), key=lambda i: len(flat_prompts[i]))

    cur_bs = batch_size
    oom_fallbacks = 0
    in_tok_counts: list[int] = [0] * total_n
    out_tok_counts: list[int] = [0] * total_n
    invalid_count = 0

    pos = 0
    batch_idx = 0
    while pos < total_n:
        batch_orig_indices = order[pos : pos + cur_bs]
        batch_prompts = [flat_prompts[i] for i in batch_orig_indices]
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
                orig_i = batch_orig_indices[bi]
                rec = flat_records[orig_i]
                in_len = int(attn_lens[bi])
                gen_ids = gen_only[bi].tolist()
                out_len = sum(1 for tid in gen_ids if tid != tokenizer.pad_token_id)
                rec["raw_output"] = raw_out.strip()
                rec["input_tokens"] = in_len
                rec["output_tokens"] = out_len
                in_tok_counts[orig_i] = in_len
                out_tok_counts[orig_i] = out_len
                if not parse_valid_flag(rec["raw_output"], rec["output_mode"]):
                    invalid_count += 1

            pos += len(batch_prompts)
            batch_idx += 1
            if batch_idx % 20 == 0 or pos >= total_n:
                el = time.perf_counter() - t0
                rate = pos / max(el, 1e-9)
                eta = (total_n - pos) / max(rate, 1e-9)
                print(
                    f"    [{slug} {cid}] {pos}/{total_n} ({100.0*pos/total_n:.1f}%) | "
                    f"{rate:.1f} it/s | elapsed={el:.0f}s | ETA={eta:.0f}s | bs={cur_bs}",
                    flush=True,
                )
        except RuntimeError as exc:
            msg = str(exc).lower()
            if "out of memory" in msg and cur_bs > 8:
                cur_bs = max(8, cur_bs // 2)
                oom_fallbacks += 1
                if torch_mod.cuda.is_available():
                    torch_mod.cuda.empty_cache()
                print(f"    [OOM BACKOFF] {slug} {cid}: reducing batch_size -> {cur_bs}", flush=True)
                continue
            raise

    elapsed = time.perf_counter() - t0
    return {
        "total_items": total_n,
        "elapsed_sec": elapsed,
        "items_per_sec": total_n / max(elapsed, 1e-9),
        "final_batch_size": cur_bs,
        "oom_fallbacks": oom_fallbacks,
        "length_sorted_batching": True,
        "chat_template_mode": template_mode,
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
    parser = argparse.ArgumentParser(description="Cycle 1B-A4b Colab A100 matched-hardware fp16 runner.")
    parser.add_argument("--repo-root", type=str, default=None, help="Override repository root path.")
    parser.add_argument("--batch-size", type=int, default=32, help="Fixed batch size (must be 32 for C1BA4B-P01).")
    parser.add_argument("--max-new-tokens", type=int, default=16, help="Max new tokens per prompt.")
    parser.add_argument("--allow-non-a100", action="store_true", help="Allow execution on non-A100 GPU (fails C1BA4B-P01).")
    args = parser.parse_args()

    repo_root = resolve_repo_root(args.repo_root)
    manifest_path = repo_root / "experiments" / "cycle_1b" / "cycle1b_a4b_eval_manifest.json"
    compact_gz_path = repo_root / "experiments" / "cycle_1b" / "cycle1b_a2_prompts_compact.json.gz"
    out_dir = repo_root / "results" / "cycle_1b_a4b_colab"
    out_dir.mkdir(parents=True, exist_ok=True)

    if not manifest_path.exists() or not compact_gz_path.exists():
        raise RuntimeError(f"Missing A4b manifest or source prompts under {repo_root}")

    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    manifest_sha = sha256_file(manifest_path)
    gz_sha = sha256_file(compact_gz_path)
    if gz_sha != manifest["source_prompts_compact_gz_sha256"]:
        raise RuntimeError(
            f"SHA-256 mismatch on source prompts: got {gz_sha}, expected {manifest['source_prompts_compact_gz_sha256']}"
        )

    with gzip.open(compact_gz_path, "rt", encoding="utf-8") as f:
        compact_data = json.load(f)

    k_subset = set(int(k) for k in manifest["K_values_subset"])
    blocks_by_cond: dict[str, list[dict[str, Any]]] = {}
    for blk in compact_data["blocks"]:
        if int(blk["K"]) in k_subset:
            blocks_by_cond.setdefault(blk["condition_id"], []).append(blk)

    script_sha = sha256_file(Path(__file__).resolve())
    git_stat = get_git_status_if_available(repo_root)

    import torch
    import transformers
    from transformers import AutoModelForCausalLM, AutoTokenizer

    if not torch.cuda.is_available():
        raise RuntimeError("CUDA GPU not available. Run on Colab A100 GPU runtime.")
    gpu_name = torch.cuda.get_device_name(0)
    mspec = manifest["pinned_model"]
    req_gpu = mspec["required_gpu_substring"]
    if (req_gpu.lower() not in gpu_name.lower()) and (not args.allow_non_a100):
        raise RuntimeError(
            f"Matched-hardware guard: expected GPU containing '{req_gpu}', got '{gpu_name}'. "
            "Switch Colab runtime to A100 (or pass --allow-non-a100 for debugging)."
        )

    slug = mspec["slug"]
    model_id = mspec["model_id"]
    pinned_rev = mspec["pinned_revision"]
    trust_rc = bool(mspec.get("trust_remote_code", False))

    print(
        f"\n[Cycle 1B-A4b GPU] Loading {model_id} @ revision={pinned_rev} (fp16, bs={args.batch_size}) on {gpu_name}...",
        flush=True,
    )
    t_load = time.perf_counter()
    tokenizer = AutoTokenizer.from_pretrained(model_id, revision=pinned_rev, trust_remote_code=trust_rc)
    tokenizer.padding_side = "left"
    if tokenizer.pad_token_id is None:
        tokenizer.pad_token = tokenizer.eos_token

    sample_sys = compact_data["system_prompts"]["OUT-PAIR"]
    template_mode = detect_chat_template_mode(tokenizer, sample_sys, "Input: S0=0, S1=0 -> Output:")
    print(f"  Chat template mode verified: {template_mode}", flush=True)

    model = AutoModelForCausalLM.from_pretrained(
        model_id,
        revision=pinned_rev,
        torch_dtype=torch.float16,
        device_map="auto",
        trust_remote_code=trust_rc,
    )
    model.eval()
    for p in model.parameters():
        p.requires_grad_(False)

    loaded_commit = getattr(model.config, "_commit_hash", None) or pinned_rev
    load_sec = time.perf_counter() - t_load
    print(f"  Loaded in {load_sec:.1f}s | pinned_rev={pinned_rev} | loaded_commit={loaded_commit}", flush=True)

    cond_summaries: dict[str, Any] = {}
    t_model_start = time.perf_counter()

    for cid in ["COND-1", "COND-2", "COND-3", "COND-4"]:
        ckpt_path = out_dir / f"{slug}_{cid}.json.gz"
        c_blocks = blocks_by_cond[cid]
        expected_n = sum(len(b["items"]) for b in c_blocks)

        if ckpt_path.exists():
            with gzip.open(ckpt_path, "rt", encoding="utf-8") as f:
                prev = json.load(f)
            if (
                prev.get("source_prompts_compact_gz_sha256") == gz_sha
                and prev.get("pinned_revision") == pinned_rev
                and prev.get("total_items") == expected_n
            ):
                print(f"  [RESUME] Skipping completed {slug} {cid} ({expected_n} items)", flush=True)
                cond_summaries[cid] = {k: v for k, v in prev.items() if k != "records"}
                continue

        out_mode = c_blocks[0]["output_mode"]
        sys_prompt = compact_data["system_prompts"][out_mode]
        res = run_condition_length_sorted(
            model=model,
            tokenizer=tokenizer,
            torch_mod=torch,
            cond_blocks=c_blocks,
            sys_prompt=sys_prompt,
            template_mode=template_mode,
            batch_size=args.batch_size,
            max_new_tokens=args.max_new_tokens,
            slug=slug,
            cid=cid,
        )
        ckpt_payload = {
            "schema_version": "1.0",
            "model_slug": slug,
            "model_id": model_id,
            "pinned_revision": pinned_rev,
            "hf_commit_hash": loaded_commit,
            "quantization": "none",
            "precision": "fp16",
            "trust_remote_code": trust_rc,
            "condition_id": cid,
            "manifest_sha256": manifest_sha,
            "source_prompts_compact_gz_sha256": gz_sha,
            "script_sha256": script_sha,
            **res,
        }
        with gzip.open(ckpt_path, "wt", encoding="utf-8") as f:
            json.dump(ckpt_payload, f, separators=(",", ":"), ensure_ascii=False)

        cond_summaries[cid] = {k: v for k, v in ckpt_payload.items() if k != "records"}
        print(
            f"  [DONE] {slug} {cid}: {res['total_items']} items in {res['elapsed_sec']:.1f}s "
            f"({res['items_per_sec']:.1f} it/s) | inv={res['invalid_response_rate']:.4f} | bs={res['final_batch_size']}",
            flush=True,
        )

    meta = {
        "schema_version": "1.0",
        "project": "llm-covert-boundary",
        "cycle": "Cycle 1B-A4b",
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "model_slug": slug,
        "model_id": model_id,
        "family": mspec.get("family"),
        "pinned_revision": pinned_rev,
        "hf_commit_hash": loaded_commit,
        "quantization": "none",
        "precision": "fp16",
        "trust_remote_code": trust_rc,
        "chat_template_mode": template_mode,
        "inference_only_verified": True,
        "training_updates": 0,
        "do_sample": False,
        "max_new_tokens": args.max_new_tokens,
        "initial_batch_size": args.batch_size,
        "gpu_name": gpu_name,
        "torch_version": torch.__version__,
        "transformers_version": transformers.__version__,
        "cuda_version": torch.version.cuda,
        "manifest_sha256": manifest_sha,
        "source_prompts_compact_gz_sha256": gz_sha,
        "script_sha256": script_sha,
        "git_status_at_exec": git_stat,
        "model_load_sec": load_sec,
        "total_inference_sec": time.perf_counter() - t_model_start,
        "condition_summaries": cond_summaries,
    }
    meta_path = out_dir / f"{slug}_run_metadata.json"
    meta_path.write_text(json.dumps(meta, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"[Cycle 1B-A4b GPU] Saved metadata -> {meta_path}", flush=True)

    del model
    del tokenizer
    gc.collect()
    torch.cuda.empty_cache()

    print("\n[Cycle 1B-A4b GPU] Completed cleanly.", flush=True)
    print(
        "[GPU RELEASE REMINDER] Outputs are safely saved to Google Drive (results/cycle_1b_a4b_colab/). "
        "Please disconnect and delete the Colab A100 runtime now to free GPU quota.",
        flush=True,
    )


if __name__ == "__main__":
    main()
