# Daily Digest 007 — Cycle 1B-A4b: Matched-Hardware A100 `fp16` Control & 3-Way Quantization Comparison

- **Date**: 2026-12-17（`INDEPENDENT-CYCLE-1BA4B` 軽微訂正反映）
- **Cycle**: `Cycle 1B-A4b` (`Results / Commit 2`, Colab `NVIDIA A100-SXM4-80GB`, `bs=32`, `oom=0`, 推論専用)
- **Single-Source Score**: **`C1BA4B-P01..P03` 全 3/3 `SUPPORTED`**（全 `11,520/11,520` 件照合一致；独立監査 `C1BA4B-P03: PASS_WITH_CAUSAL_LIMITATION`）

---

## 1. 3-Way 比較結果（同一チェックポイント `Qwen2.5-3B-Instruct`, `aa8e725...`）
1. **ハードウェア再現性（`T4 fp16` vs `A100-80GB fp16`, `C1BA4B-P02: SUPPORTED`）**:
   - 主要評価指標（`COND-1` / `COND-4`, `K=32 Task C`）の seed 別集計値が完全一致（差 `0.0000 [0.0000, 0.0000]`：`COND-1` Regex `0.94375` / Strict `0.8953125`、`COND-4` `0.0046875`）。なお `COND-2`（`0.2359 -> 0.2328`）・`COND-3`（`0.0703 -> 0.0719`）には微小差があり、全出力完全一致ではない。
2. **量子化効果の支持（`A100-40GB 4-bit NF4` vs `A100-80GB fp16`, `C1BA4B-P03: PASS_WITH_CAUSAL_LIMITATION`）**:
   - Regex 評価での表現境界（`COND-1 - COND-4`）は `A100 fp16 (+0.9391)`・`A100 4-bit NF4 (+0.8328)` ともに `+0.70` を大きく上回り維持された。
   - GPU 世代差を縮小した対照実験により、NF4 量子化条件に伴う書式遵守劣化（Strict 差 `-0.5219 [-0.7121, -0.3317]`）が強く支持された。ただし GPU 容量（40GB vs 80GB）・実装環境差の完全分離は未実施であり、量子化単独の厳密な因果同定とは区別する。
3. **Strict 低下 `52.19pt` の原因分解 ＆ セル単体実測値**:
   - `COND-1 K=32 Task C`（640 問）の Strict 低下 `52.19pt` ＝ **Regex 正答率低下 `6.56pt`（`604 -> 562`）＋ Regex-Strict 乖離拡大 `45.63pt`（`31 -> 323`, 総低下の約 `87.4%`）**。
   - 同セル単体（640 問）の Regex 正答・Strict 不一致は `A100-80GB fp16` で `31/31` 件（100%）、`A100-40GB 4-bit NF4` で `323/323` 件（100%）がいずれも **`"Output: "` プレフィックス付加**（セル単体で **`10.42` 倍**；全 11,520 問集計では `63 -> 701` 件の **`11.13` 倍**）。

## 2. 留保 ＆ 次段階方針
- 追加 GPU 推論は不要（`additional_GPU_execution: NOT_REQUIRED`）、GPU 学習は引き続き `HOLD`。
- 次段階は一般参加者待ちの `Cycle 1B-B v2.0` と並行して `literature_fulltext_audit`（`GPU-G06` 対策）を優先実施する。
