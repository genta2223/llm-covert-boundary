# Cycle 1B Hypothesis & 5-Way Verdict Framework

- **事前予測ロック**: `predictions/cycle1b_a_predictions.json`（`LOCKED_BEFORE_EXECUTION`、Commit 1 で確定）
- **対象仮説**:
  - **`H-NEW-02R`（表現依存性）**: 同一の Shannon 情報量（4 ビット = 16 クラス厳密均衡）を保持する全単射変換のもとでも、表現形式（`REP-1` 構造分解 vs `REP-2` ラベル置換 vs `REP-3` 可逆 $\mathbb{F}_2$ 線形混合）により、非 LLM 学習器（`CTRL-06B..06F`）のクラス内汎化（`Task B`）および組合せ汎化（`Task C`）が大きく変化する。
  - **`H-NEW-03R-OBS`（観測関連性）**: 例示数 $K \in \{0, 8, 16, 32\}$ および観測クラス数 $d / 16$ の増加は、`Task A`（記憶）と `Task B`（クラス内汎化）の精度と強く関連するが、`Task C`（未見ペアの組合せ汎化）では辞書記憶器（`CTRL-06B`）は $K$ を増やしても `0.0000` に留まり、構造分解解法（`CTRL-06G`）および特徴学習器との明確な乖離が生じる。
  - **`H-NEW-03R-CAUSAL`**: **`DEFERRED`**（Cycle 1B-A は CPU 非 LLM 自動校正であり、因果介入・LLM/人間比較は Cycle 1B-B / 1B-C で扱う）。

## 1. 5 分類判定規約
各予測は以下の 5 値のみで判定する：
- `SUPPORTED` / `FALSIFIED` / `INCONCLUSIVE` / `NOT_TESTED` / `INVALIDATED_BY_CONFOUND`

## 2. 反証条件 ＆ 交絡無効化条件
- **`FALSIFY-1B-01`**: `CTRL-06A`（公開規則厳密復号器）が全条件（`REP-1/2/3`, `Task A/B/C`）で `1.0000` を達成できない場合（ベンチマーク実装欠陥）。
- **`FALSIFY-1B-02`**: 辞書記憶器 `CTRL-06B` が `Task C`（未見組合せペア）で `> 0.0` の正答率を出した場合（データ漏えい・分割欠陥）。
- **`FALSIFY-1B-03`**: `CTRL-06G`（属性分解参照解法）が `REP-1`（構造分離表現）かつ $K \ge 16$ で `Task C` の高い組合せ汎化（`>= 0.90`）を達成できない場合、または `REP-2`（ラベル全単射置換）で `Task C` が崩壊（`<= 0.15`）しない場合。
- **`FALSIFY-1B-04`**: `REP-3`（可逆 $\mathbb{F}_2$ 線形混合）が `REP-1` と同一情報量であるにもかかわらず、非 LLM 表層学習器（`CTRL-06D` ロジスティック回帰等）の `Task C` 汎化低下が観測されない場合。
- **`INVALIDATE-1B-01`**: `Task A/B/C` のデータ分割に重複漏えい（`Task C` クラスが $\mathcal{D}_K$ に混入、または `Task B` インスタンスが $\mathcal{D}_K$ に混入）が検出された場合。
- **`INVALIDATE-1B-02`**: 評価セットの 16 クラス厳密均衡（$N_{\mathrm{eval}} = 256$、各クラス 16 件）または `REP-1/2/3` 間の全単射性が破綻した場合。

---

## Addendum (`INDEPENDENT-CYCLE-1BA` / `NEWFIX-07, NEWFIX-08`, 2026-12-16)
- 本ベンチマーク（Cycle 1B-A1R）の直接検証対象は非 LLM 校正用仮説 **`H-CAL-01..04`** である。
- 原仮説 `H-NEW-02R`・`H-NEW-03R-OBS` は LLM 実測前につき **`NOT_TESTED`**、`H-NEW-03R-CAUSAL` は **`DEFERRED`** を維持する。
- 反証条件および正式閾値はすべて `predictions/cycle1b_a1r_predictions.json`（`C1BA1R-P01..P04`）と**厳密一対一対応**させ、判定スクリプトは同 JSON から直接閾値を読み込む（単一ソース原則）。
