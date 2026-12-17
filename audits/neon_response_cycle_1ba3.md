# Neon Response to `INDEPENDENT-CYCLE-1BA3`

- **Target Audit**: `audits/independent_cycle_1ba3.md` (`PASS WITH LIMITATIONS`)
- **Date**: 2026-12-17
- **Decision**: **全指摘事項（小訂正 5 件 ＋ 文献拡充 ＋ `Cycle 1B-A4` 設計）を全面受諾**。

---

## 1. 表現小訂正の反映（Append-Only 厳守）
- `experiments/cycle_1b/results_1b_a3.md`、`docs/HYPOTHESIS_LEDGER.md`、`docs/BOUNDARY_MAP.md` に対し以下を反映する（既存の生 JSON・予測 JSON・Commit 1 スクリプトは 1 バイトも変更しない）：
  1. `K=16 -> 32` 単調回復は **Regex 採点限定**であり、3B の Strict Exact Match では `0.9234 -> 0.8953` の非単調性が残存することを明記。
  2. `Task B-seen` の呼称を **「クラス内汎化（既見クラス内の未見入力への汎化）」** に統一。
  3. 「スケール法則」「完全崩壊」「漸近」を「観測された 3 モデル間の傾向」「ゼロ近傍への低下」「`CTRL-06G` 水準への接近」へ修正。
  4. `Qwen2.5-3B` の `COND-1 - COND-4` 95% t-CI 上限 `1.0072` は通常 t 信頼区間による `[0, 1]` 超過であり実測異常ではない旨を注記。
  5. 7B（`4-bit NF4`・`bs=16`）および 1.5B（`revision` 未固定）の交絡を再明記し、純粋なパラメータ規模の因果効果主張を行わない。

## 2. 文献調査拡充（`GPU-G06` 対策）
- `docs/RELATED_WORK.md` に **組合せ汎化（SCAN / CFQ / COGS）**、**ICL 理論・記号帰納（Garg et al. 2022 / Akyürek et al. 2023 / Wei et al. 2023）**、および既記載の反事実・隠れ通信論文の公式 URL を追加し、進行中の文献整理である旨の限界節を追記する。

## 3. 次期ステップ方針（`Cycle 1B-A4` 優先・一般人間パイロット保留継続）
- 一般参加者向け実人間パイロット（`Cycle 1B-B v2.0`）は待機状態を維持し、GPU 学習も引き続き `HOLD` とする。
- 先に推論専用実験 **`Cycle 1B-A4`（他ファミリー検証 ＋ 同一チェックポイント量子化対照）** を Pre-Exec（Commit 1）として完全固定する：
  - **Model 1（量子化対照）**: `Qwen/Qwen2.5-3B-Instruct`（`4-bit NF4`, `bs=32` 固定, `revision = aa8e72537993ba99e69dfaafa59ed015b17504d1` — 1B-A3 `fp16` と完全同一チェックポイント）
  - **Model 2（他ファミリー）**: `microsoft/Phi-3.5-mini-instruct`（3.8B, `fp16`, `gated=False`, `revision = 2fe192450127e6a83f7441aef6e3ca586c338b77`）
