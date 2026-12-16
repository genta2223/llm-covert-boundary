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
