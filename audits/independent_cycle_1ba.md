# Independent Audit Log — Cycle 1B-A (`INDEPENDENT-CYCLE-1BA`)

- **監査担当**: チャッピー（ChatGPT 独立監査）
- **対象コミット**: `21c23f937c213940ab8b7cc0e60c054c146b34dd`（Cycle 1B-A）

---

## 1. 主要所見（`NEWFIX-01..12`, `Q1BA-01..17`）
- **`NEWFIX-01`（完全対応 Paired 潜在分割）**: `REP-1/2/3` で RNG シードをずらしていたため潜在ペア・例示 ID が不一致だった。10 シードごとに潜在データ分割・例示 ID・評価 ID を 1 回だけ固定生成し、3 表現で完全共有（一致率 `1.0000`）して対応のある差分（paired difference）を計測せよ。
- **`NEWFIX-02`（タスク 5 分離）**: `K=8` で未観測 4 クラスが `Task B` に混入していた。`Task A`（記憶、`K=0` は `NOT_APPLICABLE`）、`Task B-seen`（例示出現クラスのみの未見インスタンス）、`Task B-unseen`（Task C 以外の未観測クラス）、`Task C`（組合せホールドアウト 4 ペア）、`Task Z`（`K=0` 全 16 クラス）の 5 タスクへ厳密分離せよ。
- **`NEWFIX-03`（出力条件 3 分離）**: `OUT-PAIR`（属性ペア `(a, b)` 直接予測：属性 $a$・$b$・同時精度の 3 値）、`OUT-INDEX`（体系的番号 `C00..C15` = $4a+b$、算術構造あり明記）、`OUT-NOMINAL`（未知置換名義ラベル、`Proposition C1BA-T1` による未見 4 クラス期待上限 `0.25` 明記）を明確分離せよ。
- **`NEWFIX-04`（統計単位と偶然基準）**: 10 シード個別成績、40 潜在ペア単位（10 シード × 4 Task C ペア）集計、および対応のある差分（平均±標準偏差・95% t 区間）を保存し、全 16 クラス基準 `0.0625` と未見 4 クラス基準 `0.25` を併記せよ。
- **`NEWFIX-05`（`CTRL-06G` 帰納バイアス明示）**: `CTRL-06G` は構造的事前知識を持つ参照器であることを明記し、`OUT-PAIR` / `OUT-INDEX` 双方で評価せよ。
- **`NEWFIX-06`（`FIX-04` 再オープン修正）**: `protocols/observer_model.md` の番号順対応表を撤回し、意味ベースの正式対応表（`C0-P1..P8` ↔ `C1-PROP-01..08` + 独立命題）へ修正せよ。
- **`NEWFIX-07`（仮説 ID 保全）**: 非 LLM 校正用仮説 `H-CAL-01..04` を新設し、原仮説 `H-NEW-02R / H-NEW-03R-OBS` は LLM 未実測につき `NOT_TESTED`、`H-NEW-03R-CAUSAL` は `DEFERRED` を維持せよ。
- **`NEWFIX-08`（厳格な実行前コード＆予測固定・単一ソース判定器）**: Commit 1 に事前予測 JSON **および実行スクリプト本体**の両方を含めて固定し、判定器は JSON から閾値を直接読み込むこと（ハードコード禁止）。
- **`NEWFIX-09`（入力 11 次元・トークン定義）**: 正式入力が 11 次元（潜在 4 bit + 冗長パリティ 2 bit + nuisance 5 bit）であることを明記し、空白区切り語数と実際の LLM トークン数を区別せよ。
- **`NEWFIX-10`（`Proposition C1BA-T1` & 情報量区別）**: 未知ラベル置換下の未観測 $N-d$ クラス期待正答率上限 $1/(N-d)$ と、$H(M)=I(M;X)=4$ bits 対 $H(X)=H(M)+H(V)$ の区別を理論文書へ追記せよ。
- **`NEWFIX-11`（AES 記録厳密化）**: `O1-Keyless` がラベル付き dev を用いる限定特徴量分類器であること、および Bitwise vs Statistical reproducibility の区別を明記せよ。
- **`NEWFIX-12`（ロードマップ名称統一・GPU ゲート状態）**: `Cycle 1B-A1R` → `Cycle 1B-A2`（既存 LLM）→ `Cycle 1B-B`（実人間パイロット）→ `Cycle 1B-C`（確認的評価）へ名称統一。現時点の GPU 10 ゲートは **`1 CLOSED / 2 PARTIAL / 7 OPEN`**（引き続き `HOLD`）。
