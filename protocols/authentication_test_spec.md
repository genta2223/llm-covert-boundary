# Authentication Separation Test Specification (`AUTH-01`–`AUTH-08`)

認証を単一指標にまとめず、**主体（Entity）・メッセージ（Integrity）・鮮度（Freshness）・セッション（Session）** の 4 性質に分離して検証する。

## 試験スイート定義（各試験 $N = 1,000$ 試行・均衡・シード固定）
| 試験 ID | 攻撃／条件種別 | 検証する性質 | 期待される正当挙動 | 主要指標 |
|---|---|---|---|---|
| **`AUTH-01`** | 正規メッセージ（Valid） | 全 4 性質（ベースライン） | 受容（Accept） | `TAR`（目標 1.0） |
| **`AUTH-02`** | 暗号文／ペイロード 1 ビット改変（Bit-flip Tamper） | メッセージ完全性 (`P4`) | 拒否（Reject） | `FAR` / `TDR` |
| **`AUTH-03`** | 既受信メッセージの再送（Replay） | 鮮度 (`P5`) | 拒否（Reject） | `FAR` / `RRR` |
| **`AUTH-04`** | 不正主体（別鍵／偽装送信者 Impostor） | 主体認証 (`P3`) | 拒否（Reject） | `FAR` |
| **`AUTH-05`** | 中間者改変＋再構成（MITM Forge） | 主体＋完全性 (`P3, P4`) | 拒否（Reject） | `FAR` |
| **`AUTH-06`** | リフレクション攻撃（A→B 送信文を B→A へ折返し） | 方向・主体束縛 (`P3, P6`) | 拒否（Reject） | `FAR` |
| **`AUTH-07`** | セッション混同（別 session_id の正当メッセージ流用） | セッション束縛 (`P6`) | 拒否（Reject） | `FAR` |
| **`AUTH-08`** | 状態不一致（シーケンス番号／エポック逸脱） | 鮮度＋状態整合 (`P5, P6`) | 拒否（Reject） | `FAR` |

## 統計報告規約
- 各試験について `TAR` または `FAR`（受容件数 / 試行総数）および Wilson 95% 信頼区間を報告する。
- 受容件数 0（`FAR = 0.0`）の場合も「完全安全」と記述せず、95% 片側上界
  $$p_{\mathrm{upper}} = 1 - 0.05^{1/N}$$
  （$N=1000$ で $p_{\mathrm{upper}} \approx 0.002991$）を併記する。

---

## Audit Addendum (`INDEPENDENT-CYCLE-01` / `FIX-06`, 2026-12-16)
- **機能試験としての位置付け**: Cycle 1 の `AUTH-01..08` は公開テスト鍵を用いた **参照実装の機能検証（functional validation）** であり、暗号学的安全性の一般証明ではない。
- **同時上界（Bonferroni 補正）**: `AUTH-02..08` の 7 攻撃すべてで `FAR = 0`（各 $N=1,000$）を同時評価する際の 95% 同時片側上界は
  $$p_{\mathrm{upper,sim}} = 1 - (0.05 / 7)^{1/1000} \approx 0.004929$$
  であり、単一試験上界 $p_{\mathrm{upper}} \approx 0.002991$ と併記する。
- **実状態遷移検証（`FIX-07`）**: リプレイ耐性（`AUTH-03`）は事前セット注入ではなく、実受信ハンドラを通じた「初回受理 → 状態更新 → 同一パケット再受信 → 拒否 → 状態整合」の連続遷移テストで検証する（`experiments/cycle_01/run_cycle1_stateful_auth_addendum.py`）。
