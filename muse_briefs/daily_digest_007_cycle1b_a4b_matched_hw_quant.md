# Daily Digest 007 — Cycle 1B-A4b: Matched-Hardware A100 `fp16` Control & 3-Way Quantization Separation

- **Date**: 2026-12-17
- **Cycle**: `Cycle 1B-A4b` (`Results / Commit 2`, Colab `NVIDIA A100-SXM4-80GB`, `bs=32`, `oom=0`, 推論専用)
- **Single-Source Score**: **`C1BA4B-P01..P03` 全 3/3 `SUPPORTED`**（全 `11,520/11,520` 件照合一致）

---

## 1. 確定した 3-Way 分離結果（同一チェックポイント `Qwen2.5-3B-Instruct`, `aa8e725...`）
1. **ハードウェア差はゼロ（`T4 fp16` vs `A100-80GB fp16`, `C1BA4B-P02: SUPPORTED`）**:
   - `COND-1 K=32 Task C` の Regex（`0.94375`）および Strict Exact Match（`0.8953125`）は、T4 と A100-80GB の間で **10 seed すべて完全一致（差 `0.0000 [0.0000, 0.0000]`）**、`COND-4` も `0.0046875` で完全一致した。
2. **量子化効果の厳密確定（`A100-40GB 4-bit NF4` vs `A100-80GB fp16`, `C1BA4B-P03: SUPPORTED`）**:
   - Regex 評価での表現境界（`COND-1 - COND-4`）は `A100 fp16 (+0.9391)`・`A100 4-bit NF4 (+0.8328)` ともに `+0.70` を大きく上回り維持された。
   - 一方で Strict Exact Match の急落（`-0.5219 [-0.7121, -0.3317]`）は、ハードウェア差ではなく **4-bit NF4 量子化起因** であることが明確に分離された。
3. **Strict 劣化の具体的メカニズム**:
   - Regex 正答・Strict 不一致の原因は、`A100-80GB fp16` で `63/63`（100%）、`A100-40GB 4-bit NF4` で `701/704`（99.6%）が **`extra_prefix_text`（`"Output: "` プレフィックスの反復付加）** であり、NF4 量子化がこの書式ノイズを約 11.1 倍に増幅させた。

## 2. 留保 ＆ 次ステップ
- 1B-A4b (`A100-80GB`) と 1B-A4 (`A100-40GB`) は同一 A100-SXM4 世代だが VRAM 容量が異なる点、および単一チェックポイント限定である点を留保として明記。
- これで 1B-A3/A4 の主要交絡（他ファミリー・量子化・ハードウェア差）の切り分けが完了。GPU 学習は引き続き `HOLD`、実人間パイロット（`Cycle 1B-B v2.0`）は待機中。
