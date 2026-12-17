# Hypothesis, Scheme & Baseline Ledger (Append-Only)

- **ルール**: 本台帳は Append-Only とする。過去の仮説・反証・棄却案は削除せず、ステータス更新履歴を追記する。
- **必須フィールド**:
  - `status`: `PROPOSED` / `CONFIRMED` / `FALSIFIED` / `REJECTED`
  - `observer_class`: `O0` / `O1` / `O2` / `O3` / `O4`（複数可）
  - `security_source`: `共有秘密` / `計算量差` / `アクセス差` / `認知帯域差` / `なし`

---

## 1. 不可能性の壁仮説（Impossibility Hypotheses: H-IMP-1..3）

### `H-IMP-1` — 無非対称・公開トランスクリプト模倣不可能性
- **status**: `PROPOSED`
- **observer_class**: `O3`
- **security_source**: `なし`
- **主張**: 事前共有秘密・私的状態・計算量差のいずれも存在せず、観測者 $O_3$ が受信者と同一モデル・同一公開トランスクリプト・同等計算資源を持つ場合、$O_3$ は受信者を完全に模倣できるため、秘匿性および真正性を満たす方式は原理的に存在しない。
- **検証計画**: Cycle 1 にて形式化および同一モデル模倣ベースラインで検証。

### `H-IMP-2` — 分布不一致ステガノグラフィの統計検知限界
- **status**: `PROPOSED`
- **observer_class**: `O1`, `O2`
- **security_source**: `共有秘密`
- **主張**: 自然言語カバー分布 $P_{\mathrm{cover}}$ と符号化出力分布 $P_{\mathrm{stego}}$ の間に非ゼロの KL 情報量 $D_{\mathrm{KL}}(P_{\mathrm{stego}} \| P_{\mathrm{cover}}) > 0$ が残る限り、十分な観測メッセージ数 $n$ を持つ $O_1/O_2$ 検知器は任意の精度（ROC-AUC $\to 1$）で通信存在を検知できる。
- **検証計画**: Cycle 1–2 にて帯域（bits/token）と KL / ROC-AUC のトレードオフ曲線を計測。

### `H-IMP-3` — 非暗号的「人間難読化」の $O_1/O_2$ 崩壊
- **status**: `PROPOSED`
- **observer_class**: `O0`, `O1`, `O2`
- **security_source**: `認知帯域差`
- **主張**: 共有秘密や計算量差を伴わず、単に人間の認知帯域（記憶長・並列計算・多層置換等）のみを根拠とする符号化は、$O_0$（非支援人間）に対してのみ秘匿性を持ち、$O_1$（統計・線形攻撃）または $O_2$（補助 LLM 攻撃）に対しては多項式サンプル数で解読または検知される。
- **検証計画**: Cycle 1 にて認知帯域差ベース方式に対する $O_1$ 攻撃実験を実施。

---

## 2. 成立可能性仮説（Feasibility Hypotheses: H-FEAS-1..3）

### `H-FEAS-1` — 共有秘密エントロピー下での容量–不可視性トレードオフ
- **status**: `PROPOSED`
- **observer_class**: `O0`, `O1`, `O2`, `O3`
- **security_source**: `共有秘密`
- **主張**: 十分な事前共有秘密（鍵・コードブック・私的乱数シード）の下では、言語分布ステガノグラフィまたは構造符号化により、$O_1/O_2$ に対する低検知性（ROC-AUC $\approx 0.5$）と高復号率（BER $\to 0$）を両立する実行可能領域が存在し、その境界はレート $R$ とカバー分布エントロピーで支配される。
- **検証計画**: Cycle 1–2 で CPU/GPU 実験により容量–検知性曲線を計測。

### `H-FEAS-2` — モデル内部状態・私的 Adapter を鍵とするアクセス非対称性
- **status**: `PROPOSED`
- **observer_class**: `O0`, `O1`, `O2`, `O3`
- **security_source**: `アクセス差`
- **主張**: ベースモデルが公開されていても、送受信者のみが共有する小規模な私的 Adapter／LoRA 差分または非公開内部状態が存在する場合、$O_3$（ベースモデルのみの観測者）に対して実効鍵長に相当する秘匿性と送信者認証（高い TAR / 低い FAR）を構成できる。ただし $O_4$（重みアクセス・抽出攻撃）に対する劣化境界が存在する。
- **検証計画**: Cycle 2 以降（Colab GPU）で Adapter 差分鍵と抽出耐性を評価。

### `H-FEAS-3` — 秘匿性・不可視性・真正性の独立分離設計
- **status**: `PROPOSED`
- **observer_class**: `O0`, `O1`, `O2`, `O3`, `O4`
- **security_source**: `共有秘密`
- **主張**: 秘匿性（内容秘匿）・不可視性（存在秘匿）・真正性（相手認証・改ざん検知・リプレイ拒否）は単一機構で同時に最大化できず、認証タグ／ノンスの埋め込みが帯域と検知可能性（KL / AUC）に直接コストとして現れる。
- **検証計画**: Cycle 1 以降で TAR/FAR/tamper/replay と bits/token・AUC の同時計測を行う。

---

## 3. 候補 6 系統（Candidate Schemes: S1..S6）

### `S1` — 学習型コードブック／埋め込み量子化
- **status**: `PROPOSED`
- **observer_class**: `O0`, `O1`, `O2`, `O3`
- **security_source**: `共有秘密`
- **概要**: 共有埋め込み空間・離散コードブック（VQ 等）へメッセージを写像する符号化。同一モデル観測者 $O_3$ で崩壊する境界を測定する。

### `S2` — 言語分布ステガノグラフィ
- **status**: `PROPOSED`
- **observer_class**: `O0`, `O1`, `O2`, `O3`
- **security_source**: `共有秘密`
- **概要**: 通常言語モデルの次トークン確率分布に秘密ビットを埋め込む方式。レート $R$ と分布距離 $D_{\mathrm{KL}}$・検知 AUC の境界面を測定する。

### `S3` — 意味特徴符号化
- **status**: `PROPOSED`
- **observer_class**: `O0`, `O1`, `O2`
- **security_source**: `認知帯域差`
- **概要**: 話題・比喩・登場人物・文構造などの高次意味特徴へ情報を載せる方式。人間（$O_0$）への自然さと、統計／補助 LLM（$O_1/O_2$）による漏えい境界を検証する。

### `S4` — 私的 Adapter／Fine-Tuning 鍵方式
- **status**: `PROPOSED`
- **observer_class**: `O0`, `O1`, `O2`, `O3`, `O4`
- **security_source**: `アクセス差`
- **概要**: 送受信者が共有する小規模私的 Adapter 差分を暗黙鍵および個体認証器として用いる方式。実効鍵長・抽出耐性・認証強度を検証する。

### `S5` — LLM 媒介の標準公開鍵暗号（DH / ECDH 等）
- **status**: `PROPOSED`
- **observer_class**: `O0`, `O1`, `O2`, `O3`, `O4`
- **security_source**: `計算量差`
- **概要**: 標準公開鍵暗号・鍵交換を LLM 単体／ツール併用で実行する比較系統。新規暗号ではなく、LLM 生成乱数の実効エントロピー・計算誤り・実装漏えいの境界を定量化する。

### `S6` — 小規模エージェント創発プロトコル
- **status**: `PROPOSED`
- **observer_class**: `O0`, `O1`, `O2`, `O3`
- **security_source**: `共有秘密`
- **概要**: 参照ゲーム／協調課題で小規模モデル間に創発する通信プロトコル。敵対的デコーダ強度・帯域・共有初期化の有無による相転移を観測する。

---

## 4. 初期棄却・比較ベースライン（Rejected / Reference Baselines: R-01, R-02）

### `R-01` — 素の創発言語（観測者統制・暗号的非対称性なし）
- **status**: `REJECTED`
- **observer_class**: `O0`, `O1`, `O2`, `O3`
- **security_source**: `認知帯域差`
- **棄却理由／役割**: 「人間が読めない」ことだけを根拠とする素の創発言語は $O_1/O_2$ に対して容易に統計解読・模倣され得るため、単独の暗号方式としては初期棄却。ただし $O_0$ vs $O_1/O_2$ 乖離の診断ベースラインとしてログ比較に保持する。

### `R-02` — AES + Base64（および復活の呪文型高エントロピー符号化）
- **status**: `REJECTED`
- **observer_class**: `O0`, `O1`, `O2`, `O3`, `O4`
- **security_source**: `共有秘密`
- **棄却理由／役割**: 秘匿性は既存標準暗号で自明に最大だが、新規暗号方式ではなく、かつ表面統計（高文字エントロピー）により $O_0/O_1$ から通信存在が即座に検知される（不可視性ゼロ）。秘匿性上限・検知性下限の参照ベースラインとして全サイクルで比較対象に保持する。

---

## 5. Cycle 0 独立監査統合追記（`INDEPENDENT-CYCLE-00` / `NEON-RESP-00`, 2026-12-16）

### 5.1 候補系統の優先度裁定（ステータス追記）
- **`S1`, `S2`, `S4`**: `HOLD`（既存研究 `REF-03..06` 重複精査および Cycle 1 基礎境界確定まで GPU 実験凍結）
- **`S3`**: `PRIORITY_A`（Cycle 1 CPU にて `S3-Linear`, `S3-Noisy` の非 LLM 破綻境界を先行測定）
- **`S5`, `S6`**: `REFRAMED`（新規暗号主張を撤回し、乱数エントロピー・計算誤り・相転移の境界測定として再定義）

### 5.2 改訂版不可能性仮説（`H-IMP-1R..3R`）
- **`H-IMP-1R`** (`status: PROPOSED`, `observer_class: O3`, `security_source: なし`): 共有秘密・計算量差・アクセス差に加え、Maurer (1993) 型の独立雑音チャネル非対称性も存在しない場合、同一モデル $O_3$ に対する秘匿性・真正性は不可能。
- **`H-IMP-2R`** (`status: PROPOSED`, `observer_class: O1, O2`, `security_source: 共有秘密`): $D_{\mathrm{KL}}(P_{\mathrm{stego}} \| P_{\mathrm{cover}}) > 0$ の下では $O_1/O_2$ 検知器の優位性がサンプル数 $n$ に伴い指数的に増大する。
- **`H-IMP-3R`** (`status: PROPOSED`, `observer_class: O0, O1, O2`, `security_source: 認知帯域差`): 公開仕様のみに基づく認知帯域差符号化（`CTRL-01..03`, `S3-Linear`, 小次元 `S3-Noisy`）は非 LLM 攻撃器（`CTRL-06` / $O_1$）により容易に復号される。

### 5.3 新規作業仮説（`H-NEW-01..06`）
- **`H-NEW-01`** (`status: PROPOSED`, `observer_class: O1`, `security_source: 認知帯域差`): 16 クラス均衡データ上の公開置換（`CTRL-02`）・公開誤り訂正（`CTRL-03`）・公開 $\mathbb{F}_2$ 線形符号（`S3-Linear`）は、非 LLM $O_1$ 攻撃器により偶然補正正答率 $A_{\mathrm{norm}} \ge 0.99$ で復号される。
- **`H-NEW-02`** (`status: PROPOSED`, `observer_class: O1`, `security_source: 認知帯域差`): 制御ノイズ付き小次元線形符号（`S3-Noisy`, $n=16, k=4$, $\eta \in \{0.05, 0.10\}$）でも、公開生成行列を持つ非 LLM 最尤復号器（`CTRL-06`）は正規復号器と同等精度を達成し、LLM 固有の優位性は生じない。
- **`H-NEW-03`** (`status: PROPOSED`, `observer_class: O1, O4`, `security_source: 共有秘密`): 標準 AEAD（`CTRL-04`）は $O_1$ 攻撃者に対し偶然水準（$A_{\mathrm{norm}} \approx 0$）を維持する一方、表面文字エントロピー異常により不可視性（`P2`）は破綻する。
- **`H-NEW-04`** (`status: PROPOSED`, `observer_class: O4`, `security_source: 共有秘密`): 認証分離試験 `AUTH-01..08` において、標準 AEAD（`CTRL-04`）は `TAR = 1.0` かつ全攻撃 `FAR = 0.0`（$p_{\mathrm{upper}} \le 0.003$）を達成する。
- **`H-NEW-05`** (`status: PROPOSED`, `observer_class: O4`, `security_source: なし`): ノンスのみ付加（`S3-NonceOnly`）はリプレイ（`AUTH-03`）を拒否できても、改変（`AUTH-02`）・不正主体（`AUTH-04`）・MITM（`AUTH-05`）・リフレクション（`AUTH-06`）を阻止できない（`CE-08`）。
- **`H-NEW-06`** (`status: PROPOSED`, `observer_class: O4`, `security_source: なし`): 非暗号チェックサム（`S3-Checksum`）は偶然の 1 ビット改変（`AUTH-02`）を検知できても、意図的再計算を伴う不正主体（`AUTH-04`）・MITM（`AUTH-05`）・リフレクション（`AUTH-06`）・セッション混同（`AUTH-07`）を阻止できない（`CE-08`）。

### 5.4 棄却項目・反例・反証条件索引（`REJ-01..10`, `CE-01..10`, `FALSIFY-01..08`）
- **`REJ-01..10`**: `audits/independent_cycle_00.md` §2 参照（`status: REJECTED`, `observer_class: O0..O4`, `security_source: なし`）。
- **`CE-01..10`**: `audits/independent_cycle_00.md` §3 参照（Cycle 1 CPU にて `CE-04..08` を実験確定対象とする）。
- **`FALSIFY-01..08`**:
  - `FALSIFY-01`: `CTRL-00..03` または `S3-Linear` に対し、公開情報を持つ $O_1$ 攻撃器の $A_{\mathrm{norm}} < 0.99$ となる場合（実装バグまたは前提破綻）。
  - `FALSIFY-02`: `S3-Noisy` で非 LLM 最尤復号器が正規復号器より有意に低い精度となる場合。
  - `FALSIFY-03`: `CTRL-04`（AEAD）に対し $O_1$ 攻撃器が $A_{\mathrm{norm}} > 0.05$ を達成した場合（鍵漏えい・実装欠陥）。
  - `FALSIFY-04`: `CTRL-04` が `AUTH-01` で `TAR < 1.0` または `AUTH-02..08` のいずれかで `FAR > 0` を出した場合。
  - `FALSIFY-05`: `S3-NonceOnly` が `AUTH-02 / 04 / 05 / 06` を阻止した場合（`CE-08` 反証）。
  - `FALSIFY-06`: `S3-Checksum` が `AUTH-04 / 05 / 06 / 07` を阻止した場合（`CE-08` 反証）。
  - `FALSIFY-07`: `CTRL-05`（ランダム推測）の 10 シード平均 $A_{\mathrm{norm}}$ の 95% CI が 0 を大きく逸脱した場合（データ均衡性・乱数欠陥）。
  - `FALSIFY-08`: 独立監査再検証でシード・SHA-256・出力が不一致となる場合（`P8` 違反）。

### 5.5 Cycle 1 CPU 実証結果追記（2026-12-16）
- **`H-NEW-01..06`**: 全 6 件 **`CONFIRMED`**（`results/cycle_01/cycle1_cpu_baseline_results.json`, `C1-P01..06` 全 6/6 `CONFIRMED`, 実行時間 `2.12s`）。
- **`CE-04..08` & `REJ-07`**: 実験的に確定（`S3-Linear / S3-Noisy` で $|A_{\mathrm{legit}} - A_{O_1}| = 0.0000$、`S3-NonceOnly / S3-Checksum` で各 6/7 認証攻撃 `FAR = 1.0000`）。

### 5.6 Audit Addendum (`INDEPENDENT-CYCLE-01` — `FIX-02 / FIX-10`, 2026-12-16)
- **Cycle 1 公式位置付け**: `CPU BASELINE CALIBRATION & FUNCTIONAL VALIDATION`（LLM・実人間未実測のため、§5.5 の「`H-NEW-01..06` 全 6 件 CONFIRMED」記述を公式撤回・訂正）。
- **`H-NEW-01..06` 正当状態表**:
  - `H-NEW-01`, `H-NEW-02`, `H-NEW-03`: `NOT_TESTED`（LLM / 実人間未計測、$G_C$ 未測定・実測は $G_{\mathrm{reg},C}=0$）
  - `H-NEW-04`: `THEORETICALLY_SUPPORTED`（評価 3 参照実装のうち AEAD+AAD+リプレイ管理のみが 8 機能試験通過；必要条件の一般証明ではない）
  - `H-NEW-05`, `H-NEW-06`: `NOT_DIRECTLY_TESTED`（参照 3 実装の機能対照・`CE-08` 再現のみ）
- **`C1-P01..06` 独立監査評価種別**:
  - `C1-P01`: `PASS_AS_BASELINE` / `C1-P02`: `PASS_AS_IMPLEMENTATION_EQUIVALENCE` / `C1-P03`: `NUMERIC_PASS_INTERPRETATION_INVALID` / `C1-P04..06`: `FUNCTIONAL_PASS`。
- **`H-IMP-1R` 分割（`FIX-03`）**: 機密性 `H-IMP-1R-C` と信頼起点を欠く主体認証 `H-IMP-1R-A` に正式分離。

### 5.7 Audit Addendum (`INDEPENDENT-CYCLE-1BA` / `NEWFIX-07`, 2026-12-16) — 校正用仮説 `H-CAL-01..04` 新設
原仮説 `H-NEW-02R`・`H-NEW-03R-OBS` は LLM 実測前につき **`NOT_TESTED`**、`H-NEW-03R-CAUSAL` は **`DEFERRED`** を維持し、Cycle 1B-A1R の非 LLM 校正用仮説を **`H-CAL-01..04`** として分離登録する：
- **`H-CAL-01`** (`status: PROPOSED`, `observer_class: O1-Alg`, `security_source: なし`): 完全対応潜在分割・5 タスク分離の下で、公開規則復号器 `CTRL-06A` は全有効条件で `1.000`、REP 間潜在 ID 一致率 `1.000`、データ漏えい `0` 件を満たす（対応予測 `C1BA1R-P01`）。
- **`H-CAL-02`** (`status: PROPOSED`, `observer_class: O1-Feature`, `security_source: なし`): 完全一致辞書記憶器 `CTRL-06B` は `K=16, 32` 全表現で `Task A = 1.000` かつ `Task C = 0.000` となり、記憶と組合せ汎化の分離を保証する（対応予測 `C1BA1R-P02`）。
- **`H-CAL-03`** (`status: PROPOSED`, `observer_class: O1-Feature`, `security_source: なし`): 構造的事前知識を持つ参照器 `CTRL-06G` は `OUT-PAIR / OUT-INDEX` の `REP-1`（`K=32`）で `Task C >= 0.95` を達成し、同一潜在インスタンス上の対応差 `REP-1 - REP-3 >= 0.80` により実数線形分類器と $\mathrm{GF}(2)$ 線形の帰納バイアス不整合を確認する（対応予測 `C1BA1R-P03`）。
- **`H-CAL-04`** (`status: PROPOSED`, `observer_class: O1-Feature`, `security_source: なし`): 閉集合 16 クラス分類器 `CTRL-06D`（LogReg）・`CTRL-06F`（MLP）は `K=32 REP-1` で `Task B-seen >= 0.80` かつ `Task C = 0.000` となり、閉集合制約を確認する（対応予測 `C1BA1R-P04`）。

### 5.8 仮説定義・状態一本化表 (`INDEPENDENT-CYCLE-1BA1R` / `R08`, 2026-12-16)
| ID | 区分 | 現在の公式状態 | 対象・検証フェーズ |
|---|---|---|---|
| `H-CAL-01..04` | 非 LLM 校正仮説 | `SUPPORTED` (Cycle 1B-A1R, 8/8 gates PASS) | CPU 非 LLM 自動校正完了 |
| `H-NEW-01` | Cycle 1 原仮説 | `NOT_TESTED` (LLM/人間未実測) | Cycle 1B-A2 / 1B-B |
| `H-NEW-02` / `H-NEW-02R` | 表現依存性仮説 | `NOT_TESTED` (LLM 実測待ち) | Cycle 1B-A2（`C1BA2-P03` 両側検定） |
| `H-NEW-03` / `H-NEW-03R-OBS` | 例示数・観測関連性 | `NOT_TESTED` (LLM 実測待ち) | Cycle 1B-A2（`C1BA2-P02`） |
| `H-NEW-03R-CAUSAL` | 因果介入仮説 | `DEFERRED` | Cycle 1B-C 以降 |
| `H-NEW-04` | 認証参照実装支持 | `THEORETICALLY_SUPPORTED` | Cycle 1 機能検証範囲内 |
| `H-NEW-05`, `H-NEW-06` | 非暗号認証破綻対照 | `NOT_DIRECTLY_TESTED` (参照 3 実装機能対照のみ) | Cycle 1 機能検証範囲内 |

### 5.9 Cycle 1B-A2 既存 LLM 推論評価追記（2026-12-17）
- **`H-NEW-02R`（表現依存性、`C1BA2-P03`）**: **`SUPPORTED`**（既存オープンウェイト LLM 2 モデル・推論専用：`Qwen2.5-1.5B` `COND-1 - COND-4 = +0.5375 ± 0.1949` [`t95 = [0.3981, 0.6769]`]、`SmolLM2-1.7B` `+0.0797 ± 0.0614` [`t95 = [0.0358, 0.1236]`]）。
- **`H-NEW-03R-OBS`（記憶・汎化分離、`C1BA2-P02`）**: **`SUPPORTED`**（`Qwen2.5-1.5B` `COND-1 K=32 Task A = 0.9750 >= 0.70`, `Task C = 0.5437`）。
- **`C1BA2-P04`（対 `CTRL-06G` 非優越）**: **`SUPPORTED`**（`G_factorized = -0.4563` [`Qwen2.5-1.5B`], `-0.8688` [`SmolLM2-1.7B`]；`COND-1 - COND-2 = +0.4125 / +0.0906`）。
- **`H-NEW-01`（対実人間 $O_0$ 比較）**: 引き続き `NOT_TESTED`（Cycle 1B-B 実人間パイロット待ち）。`H-NEW-03R-CAUSAL`: `DEFERRED`。

### 5.10 Audit Addendum (`INDEPENDENT-CYCLE-1BA2` / `R09`, 2026-12-17)
- **`H-NEW-02R`**: `SUPPORTED` → **`SUPPORTED_IN_TESTED_SCOPE`**（2 オープンウェイト LLM・推論専用範囲；非 LLM `CTRL-06G` も同方向に崩壊するため LLM 固有性未確立、`FALSIFY-A2-03: TRIGGERED_QUALITATIVELY`）。
- **`H-NEW-03R-OBS`**: `SUPPORTED` → **`PARTIAL_SUPPORT`**（`C1BA2-P02` の記憶成功のみでは事前整合・非単調性 `K=16 > K=32` の十分検証にならないため）。
- **`FALSIFY-A2-01`**: **`TRIGGERED`**（両 LLM とも `CTRL-06G` に対し非優越）。

### 5.11 Cycle 1B-A3 既存 LLM スケール境界実験追記（2026-12-17；`INDEPENDENT-CYCLE-1BA3` 表現訂正反映）
- **`C1BA3-P01..P04`**: 全 4/4 **`SUPPORTED`**（`results/cycle_1b/cycle1b_a3_llm_evaluation_results.json`, 23,040/23,040 件完全性一致, HF `revision` 完全固定一致）。
- **観測された 3 モデル間の傾向（`COND-1 K=32 Task C`）**: `Qwen2.5-1.5B (0.5437) -> 3B [fp16] (0.9437, +0.4000) -> 7B [4-bit NF4] (0.9703, +0.4266)`。`K=16 -> K=32` の単調改善は **Regex 採点限定**であり、Strict Exact Match 採点では 3B で `0.9234 -> 0.8953` の非単調性が残存する。また 7B は `4-bit NF4` かつ `bs=16`、1.5B は `revision` 未固定であるため、純粋なパラメータ規模の因果効果とは主張しない。
- **`H-NEW-02R` 3 モデル間での持続（`C1BA3-P03`）**: `COND-4`（$\mathrm{GF}(2)$ 混合）の `K=32 Task C` は `1.5B (0.0063) -> 3B (0.0047) -> 7B-4bit (0.0094)` と 7B-4bit でもゼロ近傍への低下が持続し（クラス内汎化 `Task B-seen` は `0.3156 -> 0.4875 -> 0.7625` と上昇）、対応差 `COND-1 - COND-4` は `+0.5375 -> +0.9391 [0.8709, 1.0072]* -> +0.9609` へ拡大（Strict でも 3B `+0.8906`, 7B-4bit `+0.9609`；\*3B の CI 上限 `1.0072` は通常 t 信頼区間による `[0, 1]` 範囲超過であり実測異常ではない）。
- **対 `CTRL-06G` 非優越維持（`C1BA3-P04`）**: $G_{\mathrm{factorized}} = -0.0563$（3B）, `-0.0297`（7B-4bit）$\le 0$（`CTRL-06G = 1.000` 水準へ接近するが LLM 固有性未確立を維持）。

### 5.12 Cycle 1B-A4 他ファミリー検証 ＆ 同一チェックポイント量子化対照追記（2026-12-17；`INDEPENDENT-CYCLE-1BA4` 監査訂正反映）
- **`C1BA4-P01..P04`**: 自動採点 全 4/4 **`SUPPORTED`**（`results/cycle_1b/cycle1b_a4_llm_evaluation_results.json`, 23,040/23,040 件完全性一致, HF `revision` 完全固定一致, Colab `A100-SXM4-40GB`, `bs=32`；独立監査 `INDEPENDENT-CYCLE-1BA4` では `C1BA4-P02` を **`PASS_REGEX_ONLY`** と認定）。
- **同一チェックポイント量子化対照（`C1BA4-P02: PASS_REGEX_ONLY`, `Qwen2.5-3B-Instruct`, `aa8e725...`）**: `4-bit NF4 (A100)` vs `fp16 (1B-A3, T4)` の `COND-1 K=32 Task C` Regex 点推定差は `-0.0656 [-0.1100, -0.0213]`（絶対値 `0.0656 <= 0.08`）、`COND-4` は `0.0453` vs `0.0047`（両者 `< 0.05`）で表現境界（`COND-1 - COND-4 = +0.8328`）は維持。ただし ① 95% t-CI 下限が `-0.1100` であるため統計的同等性は未確立、② T4 vs A100 の実行環境差が残存するため Strict Exact Match 低下（`0.8953 -> 0.3734`, `-0.5219`）を含め NF4 単独の因果効果とは認定せず、`Cycle 1B-A4b`（同一 A100 `fp16`）で検証する。
- **他ファミリー再現（`C1BA4-P03`, `microsoft/Phi-3.5-mini-instruct`, 3.8B `fp16`）**: ゼロショット（$K=0$）正答率の上昇を伴わず、文脈内例示（$K=16, 32$）の提示に伴って性能が向上した（事前知識と文脈内帰納の厳密な因果分離は未実施）。`COND-1 K=32 Task C = 0.8078`（Regex=Strict、`K=16 -> 32` も両方単調増加 `0.7937 -> 0.8078`）に対し、`COND-4 = 0.0078`（クラス内汎化 `Task B-seen = 0.7281` との乖離 `+0.7203`）、`COND-2 = 0.0672`。対応差 `COND-1 - COND-4 = +0.8000 [0.6822, 0.9178]`、`COND-1 - COND-2 = +0.7406 [0.6098, 0.8714]` となり、`H-NEW-02R` の表現・出力形式境界が Qwen2.5 ファミリー外でも再現された（`SUPPORTED_IN_TESTED_SCOPE` を 2 ファミリーへ拡大）。
- **対 `CTRL-06G` 非優越維持（`C1BA4-P04`）**: $G_{\mathrm{factorized}} = -0.1219$（`3B 4-bit`）, `-0.1922`（`Phi-3.5-mini`）$\le 0$（LLM 固有性未確立を維持）。

### 5.13 Cycle 1B-A4b 同一ハードウェア A100 `fp16` 量子化対照追記（2026-12-17；`INDEPENDENT-CYCLE-1BA4B` 軽微訂正反映）
- **`C1BA4B-P01..P03`**: 自動採点 全 3/3 **`SUPPORTED`**（`results/cycle_1b/cycle1b_a4b_llm_evaluation_results.json`, 11,520/11,520 件一致, `NVIDIA A100-SXM4-80GB`, `bs=32`, `oom=0`, `revision = aa8e725...`；独立監査 `INDEPENDENT-CYCLE-1BA4B` では `C1BA4B-P03` を **`PASS_WITH_CAUSAL_LIMITATION`** と認定、`additional_GPU_execution: NOT_REQUIRED`）。
- **ハードウェア再現性（`C1BA4B-P02`）**: `A100-80GB fp16` vs `T4 fp16 (1B-A3)` では **主要評価指標（`COND-1` / `COND-4`, `K=32 Task C`）の seed 別集計値が完全一致（差 `0.0000 [0.0000, 0.0000]`：`COND-1` Regex `0.94375` / Strict `0.8953125`、`COND-4` `0.0046875`）**（なお `COND-2` `0.2359 -> 0.2328`・`COND-3` `0.0703 -> 0.0719` には微小差があり全出力完全一致ではない）。
- **同一世代ハードウェア量子化比較（`C1BA4B-P03: PASS_WITH_CAUSAL_LIMITATION`）**: `A100-40GB 4-bit NF4` vs `A100-80GB fp16` で、① Regex `COND-1 - COND-4` は両者 `+0.70` 以上（`+0.9391` vs `+0.8328`）を維持し表現境界の頑健性を確認、② `COND-1 K=32 Task C`（640 問）の Strict 低下 `52.19pt`（`-0.5219 [-0.7121, -0.3317]`）は **Regex 正答率低下 `6.56pt` ＋ Regex-Strict 乖離拡大 `45.63pt`（低下の約 `87.4%`）** に分解され、セル単体では `"Output: "` プレフィックス付加が `31/640 -> 323/640`（`10.42` 倍、全 11,520 問集計では `63 -> 701` 件・`11.13` 倍）へ増加した。GPU 世代差を縮小した対照実験により、NF4 量子化条件に伴う書式遵守劣化が強く支持された。ただし GPU 容量（40GB vs 80GB）・実装環境差の完全分離は未実施であり、量子化単独の厳密な因果同定とは区別する。

### 5.14 `GPU-G06` 一次論文本文精査アップデート（2026-12-17；`INDEPENDENT-CYCLE-1BA4B-CLOSURE / G06` 残存訂正 4 点反映済）
- **対象**: `docs/RELATED_WORK.md` 全面更新および `audits/literature_fulltext_audit_matrix.md`（`GPU-G06: CLOSED_WITH_LIMITATIONS`、近接一次論文 12 本対照：超近接 3 本［Bhattamishra et al. ICLR 2024 Oral, Fang et al. 2025, Korrapati et al. 2025］＋既存 9 本）。
- **新規性主張の厳格限定**: Bhattamishra et al. (2024) におけるパリティ学習困難性（対象実験条件における実証的限界であり一般的証明ではない）等を踏まえ、**$\mathbb{F}_2$ パリティ／線形混合関数の ICL 困難性・表現依存性・組合せ汎化失敗自体は既知現象の再確認**と位置づけ、本研究の貢献候補を ① 同一 4 ビット潜在課題上の 4 軸統合評価プロトコル、② 3 ファミリー（`SmolLM2 / Qwen2.5 / Phi-3.5`）・5 チェックポイント・7 実行条件・**88,960 推論レコード（共通合成プロンプト集合のモデル・実行条件横断総数）** でのクラス内汎化 vs 組合せ汎化分離と `CTRL-06G` 非優越、③ 同一世代ハードウェア対照による量子化書式ドリフトのセル単位分解（`52.19pt = 6.56pt + 45.63pt`）の 3 点へ限定し、論文内部ドラフト v0.1 へ移行した。
