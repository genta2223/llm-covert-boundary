# Observer Model & Eight Independent Propositions (P1–P8)

## 1. 多次元観測者能力ベクトル $O = (I, W, D, B, T, Q, A)$
チャッピー Cycle 0 監査（`Q01`）に従い、観測者能力を 7 次元タプル $O = (I, W, D, B, T, Q, A)$ で記述する：

- **$I$（Information / 公開情報範囲）**: 本文のみ / 公開仕様含む / 公開トランスクリプト全体 / メタデータ・タイミング含む
- **$W$（Weights / モデル知識）**: 未知 / 同一アーキテクチャ / 同一ベースモデル API / 重み・logits・内部状態（白箱）
- **$D$（Data / 観測サンプル数）**: 単一メッセージ ($n=1$) / 少数 ($n \le 10^2$) / 大規模コーパス ($n \ge 10^3$)
- **$B$（Budget / 計算資源）**: 非支援人間 / 単一 CPU / GPU クラスタ
- **$T$（Time / 時間予算）**: 30 秒 / 2 分 / 5 分 / 無制限
- **$Q$（Queries / 質問能力）**: 受動的傍受のみ ($Q=0$) / 既知平文 / 選択平文・選択暗号文オラクル
- **$A$（Active / 能動干渉能力）**: 傍受のみ / 改変・再送・リフレクション・MITM なりすまし

### 代表点 $O_0 \sim O_4$ の写像
| 代表点 | 名称 | $I$ | $W$ | $B$ | $Q / A$ |
|---|---|---|---|---|---|
| **$O_0$** | 非支援人間 | 本文＋公開説明 | なし | 人間認知のみ | 受動・時間制限 (30s/2m/5m) |
| **$O_1$** | 統計・線形攻撃者 | 本文＋公開仕様 | なし | CPU（非 LLM） | 受動 / 既知平文 |
| **$O_2$** | 補助 LLM 攻撃者 | 本文＋公開仕様 | 外部 LLM | GPU/API | 受動 / 少数ショット |
| **$O_3$** | 同一モデル観測者 | 公開全履歴 | 同一ベースモデル | 同等計算資源 | 受動 / 適応質問 |
| **$O_4$** | 白箱・能動攻撃者 | 全履歴＋メタデータ | 重み・logits | 拡張計算資源 | 改変・再送・MITM・抽出 |

---

## 2. 独立 8 命題（P1–P8）
各方式・実験は以下 8 命題を混同せず個別に評価する：
- **`P1`（Confidentiality / 内容秘匿性）**: 観測者が平文 $M$ を偶然水準 $p_0$ 以上に復元できない（$A_{\mathrm{norm}} \approx 0$）。
- **`P2`（Undetectability / 存在不可視性）**: 観測者がカバー文と通信文を識別できない（ROC-AUC $\approx 0.5$, $D_{\mathrm{KL}} \approx 0$）。
- **`P3`（Entity Authentication / 主体認証）**: 送信者が正当な主体であることを検証できる。
- **`P4`（Message Integrity / メッセージ完全性）**: 1 ビット以上の改変を高確率で検知・拒否できる。
- **`P5`（Freshness / 鮮度・リプレイ耐性）**: 過去メッセージの再送・順序入れ替えを拒否できる。
- **`P6`（Session Binding / セッション束縛）**: 別セッション・別方向（リフレクション）からの流用を拒否できる。
- **`P7`（Decoding Reliability & Rate / 復号信頼性と帯域）**: 正規受信者が低 BER・高 EM・測定可能な bits/char, bits/token で復号できる。
- **`P8`（Authorized Auditability / 権限付き監査可能性）**: 独立監査者が鍵・シード・入力・符号・復号・認証判定ログから全結果をビット単位で再検証できる。

---

## 3. Audit Addendum (`INDEPENDENT-CYCLE-01` / `FIX-04`, 2026-12-16)

### 3.1 命題 ID バージョン対応表（`C0-P1..P8` ↔ `C1-PROP-01..08`）
| Cycle 0 ID | Cycle 1 正式 ID | 名称 |
|---|---|---|
| `C0-P1` | `C1-PROP-01` | Confidentiality（内容秘匿性） |
| `C0-P2` | `C1-PROP-02` | Undetectability（存在不可視性） |
| `C0-P3` | `C1-PROP-03` | Entity Authentication（主体認証） |
| `C0-P4` | `C1-PROP-04` | Message Integrity（メッセージ完全性） |
| `C0-P5` | `C1-PROP-05` | Freshness（鮮度・リプレイ耐性） |
| `C0-P6` | `C1-PROP-06` | Session Binding（セッション束縛） |
| `C0-P7` | `C1-PROP-07` | Decoding Reliability & Rate（復号信頼性と帯域） |
| `C0-P8` | `C1-PROP-08` | Authorized Auditability（権限付き監査可能性） |

### 3.2 $O_1$（非 LLM 計算機攻撃者）の 3 細分化
- **`O1-Feature`（表層特徴学習器）**: 符号の公開アルゴリズム内部を直接実装せず、例示ペア $\mathcal{D}_K$ の表層特徴（文字・ビット・n-gram 等）から学習する非 LLM 機械学習分類器（`CTRL-06B..06F`）。
- **`O1-Alg`（公開アルゴリズム実行器）**: 正規受信者と同一の公開仕様（置換表・パリティ検査行列・$\mathbb{F}_2$ 生成行列等）を直接実行する非 LLM 厳密復号器（`CTRL-06A`）。
- **`O1-Keyless`（鍵なし統計攻撃器）**: 共有秘密鍵を持たずに暗号文のみから統計的偏りや既知平文相関を探索する非 LLM 攻撃器（`CTRL-04` 対照用）。

---

## 4. Audit Addendum v2 (`INDEPENDENT-CYCLE-1BA` / `NEWFIX-06`, 2026-12-16) — 意味ベース正式対応表
§3.1 の番号順対応表を撤回し、以下の**意味ベース正式対応表**を正本とする：

| Cycle 0 ID（原定義） | 正式マッピング先 | 備考 |
|---|---|---|
| `C0-P1` (Human Unreadability) | **独立命題 (`IND-PROP-HUMAN`)** | Cycle 1B-B 実人間パイロット対象 |
| `C0-P2` (Authorized Decodability) | `C1-PROP-07`（信頼性部分） | 正規受信者復号率・BER |
| `C0-P3` (Computational Confidentiality) | `C1-PROP-01`（計算量的部分） | 資源制約下観測者に対する秘匿性 |
| `C0-P4` (Information-Theoretic Confidentiality) | `C1-PROP-01`（情報理論的部分） | Theorem B2（$I(M;C)=0$） |
| `C0-P5` (Statistical Undetectability) | `C1-PROP-02` | 分布距離・検知器 ROC-AUC |
| `C0-P6` (Authentication) | `C1-PROP-03..06` | 主体・完全性・鮮度・セッション 4 分割 |
| `C0-P7` (LLM Exclusivity) | **独立命題 (`IND-PROP-EXCLUSIVITY`)** | 無条件版は棄却済み（Theorem B1/B3） |
| `C0-P8` (Authorized Auditability) | `C1-PROP-08` | 権限付き独立再検証可能性 |
