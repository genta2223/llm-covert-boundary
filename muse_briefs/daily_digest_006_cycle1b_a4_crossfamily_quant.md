# Daily Digest 006 — Cycle 1B-A4: Cross-Family Boundary & Same-Checkpoint Quantization Control

- **Date**: 2026-12-17
- **Cycle**: `Cycle 1B-A4` (`Results / Commit 2`, Colab `A100-SXM4-40GB`, `bs=32`, 推論専用)
- **Single-Source Score**: **`C1BA4-P01..P04` 全 4/4 `SUPPORTED`**（全 `23,040/23,040` 件照合一致）

---

## 1. 今回の核心（2 つの交絡を同時に切り分け）
1. **他ファミリー再現（`microsoft/Phi-3.5-mini-instruct`, 3.8B, `fp16`）**:
   - `COND-1`（`REP-1×PAIR`, `K=32 Task C`）= **`0.8078`**（Regex = Strict 完全一致）に対し、`COND-4`（$\mathrm{GF}(2)$ 混合）= **`0.0078`**、`COND-2`（`OUT-INDEX`）= **`0.0672`**。
   - 対応差 `COND-1 - COND-4 = +0.8000 [0.6822, 0.9178]`、`COND-1 - COND-2 = +0.7406 [0.6098, 0.8714]`。
   - `COND-4` では **クラス内汎化（既見クラス内の未見入力への汎化：`Task B-seen`）が `0.7281`** に達しても、未見組合せ `Task C` は `0.0078` に留まる（乖離 `+0.7203`）。
   - `K=16 -> 32` は Regex・Strict **双方で単調増加**（`0.7937 -> 0.8078`）。また `a` vs `b` 誤答は Qwen2.5 系より対称的（`a_ok_b_err=0.0594` vs `a_err_b_ok=0.0422`）。
2. **同一チェックポイント量子化対照（`Qwen2.5-3B-Instruct`, `aa8e725...`: `fp16 [T4]` vs `4-bit NF4 [A100]`）**:
   - Regex 採点では `COND-1 K=32 Task C`: `0.9437 -> 0.8781`（差 `-0.0656 [-0.1100, -0.0213]`, `abs <= 0.08`）、`COND-4`: `0.0047 -> 0.0453`（両者 `< 0.05`）で主要結論は逆転しない（`C1BA4-P02: SUPPORTED`）。
   - **重要な注意点**: Strict Exact Match では `3B 4-bit NF4` が `0.8953 -> 0.3734`（`-0.5219`、`704/11,520` 乖離）へ大きく低下し、NF4 量子化が「出力書式の厳密遵守」を強く劣化させる実測知見が得られた。
3. **非 LLM 参照器 `CTRL-06G` に対する非優越の継続**:
   - $G_{\mathrm{factorized}} = -0.1219$（`3B 4-bit`）, `-0.1922`（`Phi-3.5-mini`）$\le 0$（`C1BA4-P04: SUPPORTED`）。「LLM 同士だけが読める」固有性主張は引き続き不可。

## 2. ガバナンス・次ステップ候補
- 推論専用 2 ファミリー（Qwen2.5 系 1.5B/3B/7B-4bit ＋ Phi-3.5 3.8B）および同一チェックポイント量子化対照が完了。
- GPU 学習は引き続き `HOLD`、一般参加者向け人間パイロット（`Cycle 1B-B v2.0`）は待機中。次ラウンドは独立監査後に方向性を決定する。
