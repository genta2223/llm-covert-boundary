# Independent Audit Log — Cycle 1 (`INDEPENDENT-CYCLE-01`)

- **監査担当**: チャッピー（ChatGPT 独立監査）
- **対象コミット**: `8414e4e166c47813b4f2ac94ca9bd836954cdaad`（Cycle 1 CPU）

---

## 1. 主要所見サマリー
- **A. 設計・主張の整合性 (`A-01..03`)**:
  - `A-01`: Cycle 1 は LLM・人間未計測のため「仮説確認」ではなく **CPU ベースライン校正および機能検証（`CPU BASELINE CALIBRATION & FUNCTIONAL VALIDATION`）** として位置づけるべき。
  - `A-02`: `H-NEW-01..06` 全件 `CONFIRMED` の記述は過剰。`H-NEW-01/02/03` は `NOT_TESTED`、`H-NEW-05/06` は `NOT_DIRECTLY_TESTED`、`H-NEW-04` は `THEORETICALLY_SUPPORTED` へ再分類すべき。
  - `A-03`: 「AEAD が必要条件」との一般化を撤回し、「評価した 3 参照実装のうち AEAD+AAD+リプレイ管理のみが 8 機能試験を通過」へ限定すべき。
- **B. 理論文書仮定の厳密化 (`B-01..06`)**:
  - Theorem B1（確率的復号器の乱数分布・計算資源明示）、Corollary B1（無条件の $O_1$ 拡張を削除）、Theorem B2（$I(M;C)=0$ と誤りなし復号 $H(M\mid C,K)=0$・補助情報明示）、Theorem B3（計算資源・実行可能性明示）、Theorem B4（$H(M\mid C,Z)$ 修正・KL 帯域上界は `FORMALIZATION_REQUIRED`）、`H-IMP-1R` の機密性（`H-IMP-1R-C`）と認証（`H-IMP-1R-A`）分割。
- **C. 実験コード・鍵・統計・コミット手順 (`C-01..06`)**:
  - `C-01`: `CTRL-04` の決定論的公開テスト鍵（`sha256("ctrl04-key-{seed}")`）は機能試験としては可だが暗号鍵分離として不十分（`os.urandom(32)` による非公開セッション鍵分離が必要）。
  - `C-02`: $O_1$ の能力を `O1-Feature` / `O1-Alg` / `O1-Keyless` に細分化せよ。
  - `C-03`: `|mean(A_norm)|` だけでなく `mean(|A_norm|)` も併記し、文字エントロピーは不可視性の単独証明ではなく記述統計に格下げせよ。
  - `C-04`: `AUTH-01..08` の 7 攻撃同時 95% 上界には Bonferroni 補正（$p_{\mathrm{upper,sim}} = 1 - (0.05/7)^{1/1000} \approx 0.004929$）を併記せよ。
  - `C-05`: `AUTH-03` リプレイ試験は事前セット注入ではなく、実受信ハンドラ経由の「初回受理 → 状態更新 → 同一パケット再受信 → 拒否 → 状態整合」で検証せよ。
  - `C-06`: 事前予測ロックと実験実行は別コミットに分離せよ。
- **D–F. ガバナンス・命題 ID・人間評価 (`D-01..08`, `E-01..04`, `F-01..04`)**:
  - 命題 ID のバージョン対応表（`C0-P1..P8` ↔ `C1-PROP-01..08`）を追加。
  - 人間参加者データ（回答・所要時間）は合成データとは別枠の個人情報・倫理管理規約を明記。
- **Cycle 1B 事前監査所見 (`B1B-01..08`)**:
  - 記憶（`A_seen`）・クラス内汎化（`A_unseen`）・組合せ汎化（`A_composition`）を厳密分離し、単一要因分離の 3 表現条件（`REP-1/2/3`）と公正な非 LLM 対照群（`CTRL-06A..06G`）で先に自動校正せよ。

---

## 2. 是正項目（`FIX-01..10`）＆ Cycle 1B 質問（`Q1B-01..15`）
- `FIX-01`: 非公開セッション鍵分離（`os.urandom(32)`）と役割別アクセス明記。
- `FIX-02`: Cycle 1 の再位置付け・`H-NEW-01..06` 正当状態表・AEAD 必要条件表現の限定。
- `FIX-03`: `theory/impossibility_results.md` の仮定厳密化と `H-IMP-1R-C / A` 分割。
- `FIX-04`: `protocols/observer_model.md` に `C0-P1..P8` ↔ `C1-PROP-01..08` 対応表と `O1` 細分化を追加。
- `FIX-05`: `mean(|A_norm|)` と `|mean(A_norm)|` 併記、文字エントロピーの記述統計格下げ。
- `FIX-06`: `AUTH-01..08` の機能試験限定明記と Bonferroni 同時上界（`0.004929`）併記。
- `FIX-07`: 実受信ハンドラ経由の状態遷移リプレイ検証スクリプト実装・実行。
- `FIX-08`: 人間参加者データの個人情報・倫理・クラスタ反復測定規約の明記。
- `FIX-09`: Commit 1（修正＋予測ロック）と Commit 2（実験実行・結果保存）の厳格分離。
- `FIX-10`: `C1-P01..06` の独立監査評価種別（`PASS_AS_BASELINE`, `PASS_AS_IMPLEMENTATION_EQUIVALENCE`, `NUMERIC_PASS_INTERPRETATION_INVALID`, `FUNCTIONAL_PASS`）の追記。
- `Q1B-01..15`: Cycle 1B の 4 段階分割、3 課題分離、単一要因 3 表現、`CTRL-06A..06G` 対照、5 分類判定、GPU 10 ゲート（`GPU-G01..G10`）の要件。
