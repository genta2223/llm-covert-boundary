# Independent Audit Summary — `INDEPENDENT-CYCLE-1BA4`

- **Audit ID**: `INDEPENDENT-CYCLE-1BA4`
- **Target Commit**: `da5ae28d3ce3da8735c34776287ad4ac3577975b` (`Cycle 1B-A4 Results Commit 2`)
- **Overall Verdict**: **`PASS WITH LIMITATIONS`**
- **Scope Audited**: Commit 1 不変性・23,040 件生レコード完全性・単一ソース自動採点（`C1BA4-P01..P04`）・量子化対照解釈・他ファミリー再現性・`docs/RELATED_WORK.md`。

---

## 1. 確認された強み（PASS 項目）
1. **Commit 分離 ＆ 完全性**: Commit 1 固定 4 ファイルおよび過去成果物が diff 0 で維持され、全 `23,040/23,040` レコードおよび pinned HF `revision` SHA が完全一致した。
2. **他ファミリー再現性（`C1BA4-P03`）**: `microsoft/Phi-3.5-mini-instruct` (3.8B, `fp16`) で `COND-1 - COND-4 = +0.8000 [0.6822, 0.9178]`（Regex・Strict 同一）およびクラス内汎化 `Task B-seen (0.7281)` vs 組合せ汎化 `Task C (0.0078)` の分離が再現された。
3. **非優越の維持（`C1BA4-P04`）**: 両モデルとも $G_{\mathrm{factorized}} \le 0$（対 `CTRL-06G = 1.000`）。

## 2. 指摘された表現小訂正 ＆ 限界（3 点）
1. **`K=0` vs `K=16, 32` の因果断定表現の修正**: 「ゼロショット事前分布ではなく文脈内帰納による」という断定は強すぎるため、「ゼロショット（$K=0$）正答率の上昇を伴わず、文脈内例示（$K=16, 32$）の提示に伴って性能が向上した（事前知識と文脈内帰納の厳密な因果分離は未実施）」へ修正すべき。
2. **量子化対照（`C1BA4-P02`）の限定判定（`PASS_REGEX_ONLY`）**:
   - Regex 点推定差 `-0.0656` は事前規定閾値 `0.08` を満たすが、95% t-CI 下限が `-0.1100` であり統計的同等性（equivalence）は未確立である。
   - 1B-A3 (`fp16`) は Colab `T4`、1B-A4 (`4-bit NF4`) は Colab `A100` で実行されており、ハードウェア環境差が残存するため、Strict Exact Match 低下（`-0.5219`）を含め NF4 単独の因果効果とは認定できない。
   - したがって `C1BA4-P02` の独立監査判定は **`PASS_REGEX_ONLY`** と位置づける。
3. **`docs/RELATED_WORK.md` の「直交操作」表現の限定**: 完全要因計画（full factorial design）との誤認を避けるため、「2 条件軸を独立に変化させる部分的対照設計（完全要因計画ではない）」へ修正すべき。
4. **次期優先タスク**: ハードウェア環境差の交絡を完全に除去するため、同一ハードウェア（A100, `bs=32`）上で `Qwen2.5-3B-Instruct (fp16)` を実行する **`Cycle 1B-A4b`（Matched-Hardware Quantization Control）** を先行実施すべき。
