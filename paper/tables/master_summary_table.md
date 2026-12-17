# Master Summary Table — All 7 Frozen LLM Execution Runs & Non-LLM Reference (`CTRL-06G`)

- **Scope**: 3 model families (`SmolLM2`, `Qwen2.5`, `Phi-3.5`), 5 checkpoints, 7 execution runs, **88,960 total inference records** (aggregate across shared synthetic prompt sets, not 88,960 unique prompts).
- **Source**: Loaded directly from immutable `results/cycle_1b/cycle1b_a{1r,2,3,4,4b}_*.json` and `cycle1b_a2_raw_integrity_and_sensitivity.json` (zero hardcoded numbers).

| Run (Model / Precision / GPU) | Cycle | Records | `COND-1` K32 C (Regex) | `COND-1` K32 C (Strict) | `COND-2` K32 C | `COND-3` K32 C | `COND-4` K32 C (Regex) | `COND-4` K32 C (Strict) | `COND-4` K32 B-seen | `COND-1 - COND-4` (Regex) | $G_{\mathrm{factorized}}$ |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| SmolLM2-1.7B (fp16, T4) | 1B-A2 | 15,680 | `0.1313` | `0.1281` | `0.0406` | `0.0250` | `0.0516` | `0.0469` | `0.1656` | `+0.0797` | `-0.8688` |
| Qwen2.5-1.5B (fp16, T4) | 1B-A2 | 15,680 | `0.5437` | `0.5437` | `0.1313` | `0.0000` | `0.0063` | `0.0063` | `0.3156` | `+0.5375` | `-0.4563` |
| Qwen2.5-3B (fp16, T4) | 1B-A3 | 11,520 | `0.9437` | `0.8953` | `0.2359` | `0.0703` | `0.0047` | `0.0047` | `0.4875` | `+0.9391` | `-0.0563` |
| Qwen2.5-3B (fp16, A100-80G) | 1B-A4b | 11,520 | `0.9437` | `0.8953` | `0.2328` | `0.0719` | `0.0047` | `0.0047` | `0.4906` | `+0.9391` | `-0.0563` |
| Qwen2.5-3B (4-bit NF4, A100-40G) | 1B-A4 | 11,520 | `0.8781` | `0.3734` | `0.1078` | `0.0500` | `0.0453` | `0.0094` | `0.3812` | `+0.8328` | `-0.1219` |
| Qwen2.5-7B (4-bit NF4, T4) | 1B-A3 | 11,520 | `0.9703` | `0.9703` | `0.1562` | `0.0578` | `0.0094` | `0.0094` | `0.7625` | `+0.9609` | `-0.0297` |
| Phi-3.5-mini (fp16, A100-40G) | 1B-A4 | 11,520 | `0.8078` | `0.8078` | `0.0672` | `0.0078` | `0.0078` | `0.0078` | `0.7281` | `+0.8000` | `-0.1922` |
| **`CTRL-06G` (Non-LLM Factorized Ref.)** | 1B-A1R | — | **`1.0000`** | `1.0000` | `1.0000` | `0.0016` | **`0.0000`** | `0.0000` | `0.2714` | `+1.0000` | `0.0000` |
