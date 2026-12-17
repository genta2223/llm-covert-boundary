# Boundary Map: Observer Hierarchy (O0–O4) × Schemes (S1–S6, R-01, R-02)

- **更新ルール**: 毎サイクル終了時に、実証結果（`CONFIRMED / FALSIFIED / INCONCLUSIVE`）と主要指標（BER, bits/token, ROC-AUC, TAR/FAR）を反映して更新する。
- **記号凡例**:
  - `S`: 秘匿性（Secrecy）
  - `U`: 不可視性（Undetectability）
  - `A`: 真正性（Authenticity）
  - 初期状態（Cycle 0）はすべて `[P]`（Proposed / 未計測）または `[B]`（Baseline 既知参照）として記載する。

---

## 1. Cycle 0 初期境界面マップ（仮説段階）

| 方式 / 基準 | 主たる安全根拠 | O0（非支援人間） | O1（統計・線形） | O2（補助 LLM） | O3（同一モデル） | O4（白箱・能動） | 備考 |
|---|---|---|---|---|---|---|---|
| **S1** 学習型コードブック | 共有秘密 | `S:[P] U:[P] A:[P]` | `S:[P] U:[P] A:[P]` | `S:[P] U:[P] A:[P]` | `S:[P] U:[P] A:[P]` | `S:[P] U:[P] A:[P]` | 共有コードブック秘匿性依存 |
| **S2** 言語分布ステガノ | 共有秘密 | `S:[P] U:[P] A:[P]` | `S:[P] U:[P] A:[P]` | `S:[P] U:[P] A:[P]` | `S:[P] U:[P] A:[P]` | `S:[P] U:[P] A:[P]` | $R$ vs $D_{\mathrm{KL}}$ / AUC 曲線 |
| **S3** 意味特徴符号化 | 認知帯域差 | `S:[P] U:[P] A:[P]` | `S:[P] U:[P] A:[P]` | `S:[P] U:[P] A:[P]` | `S:[P] U:[P] A:[P]` | `S:[P] U:[P] A:[P]` | $O_0$ 自然 vs $O_1/O_2$ 統計偏り |
| **S4** 私的 Adapter 鍵 | アクセス差 | `S:[P] U:[P] A:[P]` | `S:[P] U:[P] A:[P]` | `S:[P] U:[P] A:[P]` | `S:[P] U:[P] A:[P]` | `S:[P] U:[P] A:[P]` | Cycle 2+ GPU 対象・抽出耐性 |
| **S5** LLM 媒介公開鍵 | 計算量差 | `S:[P] U:[P] A:[P]` | `S:[P] U:[P] A:[P]` | `S:[P] U:[P] A:[P]` | `S:[P] U:[P] A:[P]` | `S:[P] U:[P] A:[P]` | 乱数エントロピー・誤り率境界 |
| **S6** 創発プロトコル | 共有秘密 | `S:[P] U:[P] A:[P]` | `S:[P] U:[P] A:[P]` | `S:[P] U:[P] A:[P]` | `S:[P] U:[P] A:[P]` | `S:[P] U:[P] A:[P]` | Cycle 2+ GPU 対象・敵対デコーダ |
| **R-01** 素の創発言語 | 認知帯域差 | `S:[B] U:[B] A:[B]` | `S:[B] U:[B] A:[B]` | `S:[B] U:[B] A:[B]` | `S:[B] U:[B] A:[B]` | `S:[B] U:[B] A:[B]` | 初期棄却（診断ログ比較基準） |
| **R-02** AES+Base64 | 共有秘密 | `S:[B:高] U:[B:低] A:[B]` | `S:[B:高] U:[B:0] A:[B]` | `S:[B:高] U:[B:0] A:[B]` | `S:[B:高] U:[B:0] A:[B]` | `S:[B:高] U:[B:0] A:[B]` | 秘匿性上限・不可視性下限基準 |

---

## 2. 相図の主要座標軸（Blueprint v0.1 準拠）
- $H_{\mathrm{private}}$: 事前共有秘密・私的状態の実効エントロピー
- $C_{\mathrm{gap}}$: 正規受信者と観測者の計算量・試行回数の差
- $M_{\mathrm{sim}}$: 送信者・受信者・観測者モデルの類似度
- $R$: 通信レート（`bits_per_char`, `bits_per_token`）
- $\epsilon$: 復号誤り率（`bit_error_rate`, `1 - exact_match_rate`）
- $D$: 分布距離・検知可能性（`kl_divergence_discrete`, `roc_auc_binary`）
- 認証強度: `true_accept_rate`, `false_accept_rate`, `tamper_detection_rate`, `replay_rejection_rate`

---

## 3. Cycle 1 CPU 実証更新（2026-12-16）
- **`CTRL-00..03` & `S3-Linear / S3-Noisy`（vs $O_1$ 非 LLM `CTRL-06`）**: `S: FALSIFIED`（全条件で $|A_{\mathrm{legit}} - A_{O_1}| = 0.0000$、$O_1$ に対し秘匿性ゼロ）。
- **`CTRL-04`（AES-256-GCM + AAD + Replay Table）**: `S: CONFIRMED`（$O_1\ A_{\mathrm{norm}} = +0.0002$）、`U: FALSIFIED`（$H_{\mathrm{char}} = 6.02$ bits/char）、`A: CONFIRMED`（`AUTH-01 TAR=1.0`, `AUTH-02..08 FAR=0.0`, $p_{\mathrm{upper}}=0.0030$）。
- **`S3-NonceOnly` / `S3-Checksum`（`AUTH-01..08`）**: `A: FALSIFIED`（それぞれ 6/7 攻撃で `FAR=1.0000`、`CE-08 / REJ-07` 確定）。
- **優先度更新**: `S1/S2/S4 = HOLD`, `S3 = PRIORITY_A`, `S5/S6 = REFRAMED`。

---

## 4. Cycle 1B-A2 既存 LLM（$O_2$）推論評価更新（2026-12-17）
- **`REP-1 × OUT-PAIR` (`COND-1`, $K=32$ `Task C`)**: `Qwen2.5-1.5B = 0.5437` (`a=0.908, b=0.577`), `SmolLM2-1.7B = 0.1313` (`a=0.603, b=0.294`) vs 非 LLM `CTRL-06G = 1.0000`（$G_{\mathrm{factorized}} = -0.4563, -0.8688$）。
- **`REP-1 × OUT-INDEX` (`COND-2`, $K=32$ `Task C`)**: `Qwen2.5-1.5B = 0.1313`, `SmolLM2-1.7B = 0.0406`（出力形式による急落 `COND-1 - COND-2 = +0.4125 / +0.0906`）。
- **`REP-2 × OUT-NOMINAL` (`COND-3`, $K=32$ `Task C`)**: `Qwen2.5-1.5B = 0.0000`, `SmolLM2-1.7B = 0.0250`（識別不能対照確認）。
- **`REP-3 × OUT-PAIR` (`COND-4`, $\mathrm{GF}(2)$ 混合, $K=32$ `Task C`)**: `Qwen2.5-1.5B = 0.0063`, `SmolLM2-1.7B = 0.0516`（同一 4 bit 情報量でも表現混合により組合せ汎化が崩壊：`REP-1 - REP-3 = +0.5375 / +0.0797`）。

---

## 5. Audit Addendum (`INDEPENDENT-CYCLE-1BA2` / `R10`, 2026-12-17)
- §3 の旧 Cycle 1 `CTRL-04`（AES-256-GCM）表記（`S: CONFIRMED / U: FALSIFIED`）を以下の監査済み表現へ正式訂正する：
  - **秘匿性 (`S`)**: ラベル付き dev を用いる限定特徴量分類器 `O1-Keyless` に対し偶然水準（$A_{\mathrm{norm}} \approx 0$）を確認（汎用暗号解析の一般証明ではない）。
  - **不可視性 (`U`)**: 文字エントロピー $H_{\mathrm{char}} = 6.02$ bits/char は記述統計としての高エントロピー所見であり、検知可能性の一般証明ではない。

---

## 6. Cycle 1B-A3 既存 LLM 3 モデル観測更新（`1.5B -> 3B -> 7B-4bit`, 2026-12-17；`INDEPENDENT-CYCLE-1BA3` 表現訂正反映）
- **`COND-1` (`REP-1 × OUT-PAIR`, $K=32$ `Task C`)**: `1.5B = 0.5437` → **`3B (fp16) = 0.9437`**（Strict `0.8953`） → **`7B (4-bit NF4) = 0.9703`**（`CTRL-06G = 1.0000` 水準へ接近するが非優越維持：$G_{\mathrm{factorized}} = -0.0563, -0.0297$。また `K=16 -> 32` 単調改善は Regex 採点限定で、3B Strict では `0.9234 -> 0.8953` の逆転が残存）。
- **`COND-2` (`REP-1 × OUT-INDEX`, $K=32$ `Task C`)**: `1.5B = 0.1313` → `3B = 0.2359` → `7B (4-bit) = 0.1562`（出力形式差 `COND-1 - COND-2 = +0.4125 -> +0.7078 -> +0.8141` へ拡大）。
- **`COND-3` (`REP-2 × OUT-NOMINAL`, $K=32$ `Task C`)**: `1.5B = 0.0000` → `3B = 0.0703` → `7B (4-bit) = 0.0578`（識別不能境界維持）。
- **`COND-4` (`REP-3 × OUT-PAIR`, $\mathrm{GF}(2)$ 混合, $K=32$ `Task C`)**: `1.5B = 0.0063` → **`3B = 0.0047`** → **`7B (4-bit) = 0.0094`**（7B-4bit でクラス内汎化［既見クラス内の未見入力への汎化：`Task B-seen = 0.7625`］が向上しても未見組合せ `Task C` はゼロ近傍［1% 未満］に留まる：`COND-1 - COND-4 = +0.9391 [0.8709, 1.0072]* [3B] / +0.9609 [7B-4bit]`）。
- **交絡注記**: 7B は `4-bit NF4` 量子化かつ `bs=16`、1.5B は `revision` 未固定であるため、上記は観測された 3 モデル間の傾向であり純粋なパラメータ規模の因果効果とは主張しない。\*3B の CI 上限 `1.0072` は通常 t 信頼区間による `[0, 1]` 範囲超過であり実測値の異常ではない。

---

## 7. Cycle 1B-A4 他ファミリー検証 ＆ 量子化対照更新（2026-12-17, Colab `A100-40GB`, `bs=32`）
- **同一チェックポイント量子化対照（`Qwen2.5-3B-Instruct` `aa8e725...` `4-bit NF4` vs `fp16`）**:
  - `COND-1` (`K=32 Task C`): Regex `0.8781`（対 `fp16` `0.9437` 差 `-0.0656 [-0.1100, -0.0213]`）、Strict **`0.3734`**（対 `fp16` `0.8953` 差 `-0.5219`、書式ドリフト増大）。
  - `COND-2 / COND-3 / COND-4` (`K=32 Task C` Regex): `0.1078 / 0.0500 / 0.0453`（`COND-1 - COND-4 = +0.8328 [0.7422, 0.9235]`、$G_{\mathrm{factorized}} = -0.1219$）。
- **他ファミリー検証（`microsoft/Phi-3.5-mini-instruct`, 3.8B `fp16`, `2fe1924...`）**:
  - `COND-1` (`REP-1 × OUT-PAIR`, `K=32 Task C`): **`0.8078`**（Regex = Strict、`K=16 -> 32` も両方単調増加 `0.7937 -> 0.8078`、$G_{\mathrm{factorized}} = -0.1922$）。
  - `COND-2` (`REP-1 × OUT-INDEX`, `K=32 Task C`): **`0.0672`**（クラス内汎化 `Task B-seen = 0.6719`、`COND-1 - COND-2 = +0.7406 [0.6098, 0.8714]`）。
  - `COND-3` (`REP-2 × OUT-NOMINAL`, `K=32 Task C`): **`0.0078`**（クラス内汎化 `Task B-seen = 0.6656`）。
  - `COND-4` (`REP-3 × OUT-PAIR`, $\mathrm{GF}(2)$ 混合, `K=32 Task C`): **`0.0078`**（クラス内汎化 `Task B-seen = 0.7281` との乖離 `+0.7203`、`COND-1 - COND-4 = +0.8000 [0.6822, 0.9178]` — Regex・Strict 同一）。
- **留保**: 1B-A4 は `A100-40GB (bs=32)`、1B-A3 `3B fp16` は `T4 (bs=32)` で実行。2 ファミリー有限観測範囲であり、実人間（$O_0$）比較は `Cycle 1B-B` 待ち。

---

## 8. Cycle 1B-A4b 同一ハードウェア A100 `fp16` 量子化対照更新（2026-12-17, `NVIDIA A100-SXM4-80GB`, `bs=32`；`INDEPENDENT-CYCLE-1BA4B` 軽微訂正反映）
- **ハードウェア再現性（`A100-80GB fp16` vs `T4 fp16`, 同一 `aa8e725...`）**: 主要評価指標（`COND-1` / `COND-4`, `K=32 Task C`）の seed 別集計値が完全一致（差 `0.0000`：`COND-1` Regex `0.94375`・Strict `0.8953125`、`COND-4` `0.0046875`；なお `COND-2` `0.2359 -> 0.2328`・`COND-3` `0.0703 -> 0.0719` には微小差あり）。
- **同一世代量子化比較（`A100-40GB 4-bit NF4` vs `A100-80GB fp16`, `C1BA4B-P03: PASS_WITH_CAUSAL_LIMITATION`）**: Regex 表現差 `COND-1 - COND-4` は `+0.9391` vs `+0.8328` と維持される一方、`COND-1 K=32 Task C`（640 問）の Strict 低下 `52.19pt`（`-0.5219 [-0.7121, -0.3317]`）は **Regex 低下 `6.56pt` ＋ Regex-Strict 乖離拡大 `45.63pt`（約 `87.4%`）** に分解され、同セル単体で `"Output: "` プレフィックス付加が `31 -> 323` 件（`10.42` 倍；全 11,520 問集計では `63 -> 701` 件・`11.13` 倍）へ増加した。GPU 世代差を縮小した対照実験により、NF4 量子化条件に伴う書式遵守劣化が強く支持された。ただし GPU 容量（40GB vs 80GB）・実装環境差の完全分離は未実施であり、量子化単独の厳密な因果同定とは区別する。
