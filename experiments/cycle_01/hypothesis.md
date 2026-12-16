# Cycle 1 Hypothesis & Falsification Criteria

- **事前予測ロック**: `predictions/cycle01_predictions.json`（`LOCKED_BEFORE_EXECUTION`）
- **対象仮説**: `H-IMP-3R`, `H-NEW-01..06`, `CE-04..08`, `REJ-06..09`

## 1. Cycle 1 事前予測（`C1-P01`〜`C1-P06`）
1. **`C1-P01` (`H-NEW-01 / H-IMP-3R`)**: 公開情報のみを用いる `CTRL-00..03`（無ノイズ）および `S3-Linear` に対し、非 LLM $O_1$ 攻撃器（`CTRL-06`）は全 10 シードで $A_{\mathrm{norm}} \ge 0.99$ を達成する。
2. **`C1-P02` (`H-NEW-02 / Theorem B3`)**: 制御ノイズ付き `S3-Noisy`（$\eta \in \{0.0, 0.05, 0.10\}$）において、公開生成行列を持つ非 LLM 最尤復号器は正規復号器と完全一致（$|A_{\mathrm{legit}} - A_{O_1}| = 0.0$）する。
3. **`C1-P03` (`H-NEW-03 / R-02`)**: 標準 AEAD（`CTRL-04`: AES-256-GCM）は $O_1$ 攻撃者に対し偶然水準（$|\bar{A}_{\mathrm{norm}}| \le 0.02$）を維持する一方、高い文字エントロピー（$> 5.5$ bits/char）により不可視性（`P2`）を欠く。
4. **`C1-P04` (`H-NEW-04`)**: `AUTH-01..08`（各 $N=1000$）において、`CTRL-04` は `AUTH-01 TAR = 1.0`、全攻撃 `AUTH-02..08 FAR = 0.0`（$p_{\mathrm{upper}} \le 0.003$）を達成する。
5. **`C1-P05` (`H-NEW-05 / CE-08`)**: `S3-NonceOnly` はリプレイ（`AUTH-03`）のみ拒否し、改変・不正主体・MITM・リフレクション（`AUTH-02, 04, 05, 06`）を阻止できない（`FAR >= 0.95`）。
6. **`C1-P06` (`H-NEW-06 / CE-08`)**: `S3-Checksum` は 1 ビット改変（`AUTH-02`）を検知できても、再計算可能な不正主体・MITM・リフレクション・セッション混同（`AUTH-04, 05, 06, 07`）を阻止できない（`FAR >= 0.95`）。

## 2. 反証条件（`FALSIFY-01..08`）
`docs/HYPOTHESIS_LEDGER.md` §5.4 の `FALSIFY-01..08` をそのまま適用する。
