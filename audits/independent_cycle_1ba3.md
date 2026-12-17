# Independent Audit Summary — `INDEPENDENT-CYCLE-1BA3`

- **Audit ID**: `INDEPENDENT-CYCLE-1BA3`
- **Target Commit**: `acbfa4a85ec233ce676d61ef63d349b393172352` (`Cycle 1B-A3 Results Commit 2`)
- **Overall Verdict**: **`PASS WITH LIMITATIONS`**
- **Scope Audited**: Commit 1 不変性・23,040 件生レコード完全性・単一ソース自動採点（`C1BA3-P01..P04`）・3 スケール結果文書・`docs/RELATED_WORK.md`。

---

## 1. 確認された強み（PASS 項目）
1. **Commit 分離 ＆ 完全性**: Commit 1 の固定 4 ファイル（予測 JSON・マニフェスト・Colab 推論スクリプト・CPU 評価器）が diff 0 で維持され、全 `23,040/23,040` レコードおよび pinned HF `revision` SHA が完全一致した。
2. **単一ソース自動採点の再現性**: `C1BA3-P01..P04` が 4/4 `SUPPORTED` と自動判定され、Regex 採点と Strict Exact Match 採点が併記されている。
3. **非優越と限界の誠実な記録**: `G_factorized <= 0`（対 `CTRL-06G = 1.000`）の維持および 7B の `4-bit NF4` 量子化条件が明示されている。

## 2. 指摘された表現小訂正 ＆ 限界（Limitations / Required Minor Fixes）
1. **`K=16 -> 32` 単調回復の限定**: `Qwen2.5-3B` の Strict Exact Match 採点では `K=16 (0.9234) -> K=32 (0.8953)` と逆転が残存する。したがって単調改善は **Regex 採点限定**であり、Strict 採点では 3B で非単調性が残る旨を明記すべき。
2. **`Task B-seen` の正確な定義**: `Task B-seen` を「単純暗記」と表現するのは不正確であり、**「クラス内汎化（既見クラス内の未見入力への汎化）」** と正確に表記すべき。
3. **過剰表現の抑制**: 3 チェックポイント（1.5B / 3B / 7B-4bit）の有限観測に対して「スケール法則」「完全崩壊」「漸近」といった強い一般化表現は避け、「観測された 3 モデル間の傾向」「ゼロ近傍への低下」「`CTRL-06G` 水準への接近」へ抑えるべき。
4. **3B 対応差 95% t-CI 上限 `1.0072` の注記**: 通常の正規/t 信頼区間による `[0, 1]` 範囲超過であり、実測値の異常ではない旨を注記すべき。
5. **量子化・バッチサイズ・`revision` 交絡の明記**: 7B は `4-bit NF4` 量子化かつ `bs=16`、1.5B（1B-A2）は `revision` 未固定であるため、1.5B→3B→7B-4bit の差を純粋なパラメータ規模の因果効果とは主張できない。
6. **文献調査の領域不足（`GPU-G06` 対策）**: `docs/RELATED_WORK.md` に **組合せ汎化（SCAN / CFQ / COGS）** および **ICL 理論・記号帰納（Garg et al. / Akyürek et al. / Wei et al.）** の一次論文整理と公式 URL、ならびに未完了調査の限界節を追記すべき。
7. **次期検証の優先課題**: 単一ファミリー（Qwen2.5 系）および 7B 量子化交絡を解消するため、**同一チェックポイント量子化対照（3B `fp16` vs 3B `4-bit NF4`）** と **他ファミリー検証（例：`Phi-3.5-mini-instruct`）** を推論専用（`Cycle 1B-A4`）で実施すべき。
