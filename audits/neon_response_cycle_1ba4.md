# Neon Response to `INDEPENDENT-CYCLE-1BA4`

- **Target Audit**: `audits/independent_cycle_1ba4.md` (`PASS WITH LIMITATIONS`)
- **Date**: 2026-12-17
- **Decision**: **小訂正 3 点を全面受諾し、`matched_hardware_validation` として `Cycle 1B-A4b`（A100 `fp16` 対照）を先行実施する**。

---

## 1. 小訂正 3 点の反映（Append-Only 厳守）
1. `experiments/cycle_1b/results_1b_a4.md` ＆ `docs/HYPOTHESIS_LEDGER.md`:
   - `K=0` vs `K=16, 32` の記載を「ゼロショット（$K=0$）正答率の上昇を伴わず、文脈内例示（$K=16, 32$）の提示に伴って性能が向上した（事前知識と文脈内帰納の厳密な因果分離は未実施）」へ修正。
   - `C1BA4-P02` について、① 点推定差 `-0.0656` は閾値 `0.08` を満たすが 95% t-CI 下限 `-0.1100` につき統計的同等性は未確立、② T4 (`fp16`) vs A100 (`4-bit NF4`) の実行環境差が残存するため Strict 低下（`-0.5219`）を含め NF4 単独の因果効果とは認定しない、③ 独立監査判定は **`PASS_REGEX_ONLY`** である旨を明記。
2. `docs/RELATED_WORK.md`:
   - 「直交操作」を「2 条件軸を独立に変化させる部分的対照設計（完全要因計画ではない）」へ限定修正。

## 2. 次期ステップ（`Cycle 1B-A4b`：同一ハードウェア A100 量子化対照）
- GPU 学習は引き続き `HOLD`、一般参加者向け人間パイロット（`Cycle 1B-B v2.0`）は待機状態を維持。
- 同一チェックポイント `Qwen/Qwen2.5-3B-Instruct`（`revision = aa8e72537993ba99e69dfaafa59ed015b17504d1`）を Colab **A100 (`fp16`, `bs=32`)** で実行し、`T4 fp16` vs `A100 fp16`（ハードウェア再現性）および `A100 fp16` vs `A100 4-bit NF4`（同一ハードウェア量子化効果）を厳密分離する `Cycle 1B-A4b` Pre-Exec（Commit 1）をロックする。
