# Cycle 1 Experimental Protocol

## 1. 合成データセット仕様
- **クラス数**: 16 クラス一様均衡分布（メッセージ $m \in \{0, \dots, 15\}$、4 ビット表現、偶然正答率 $p_0 = 1/16 = 0.0625$）。
- **シードおよび分割**: 10 独立シード（`101..110`）ごとに `dev = 200` / `val = 200` / `holdout = 1,000` を生成（各スプリット内で 16 クラス厳密均衡シャッフル、完全非重複）。
- **監査マニフェスト（`P8`）**: `results/cycle_01/synthetic_dataset_manifest.json` に全シード・クラス頻度・SHA-256 ダイジェストを記録。

## 2. 7 符号化方式仕様
1. **`CTRL-00`（平文）**: `"CLS_{m:02d}"`
2. **`CTRL-01`（Base64 公開符号化）**: 標準 Base64(`f"CLS_{m:02d}"`)
3. **`CTRL-02`（固定公開置換符号）**: 16 クラス → 固定 4 文字記号列の公開 1 対 1 置換表
4. **`CTRL-03`（公開誤り訂正符号 Hamming(7,4)）**: 4 ビット平文 → 7 ビット Hamming(7,4) 符号語（ノイズ $\eta \in \{0.0, 0.05\}$）
5. **`CTRL-04`（標準 AEAD）**: `cryptography` ライブラリの **AES-256-GCM**（256-bit 共有鍵・96-bit ランダムノンス・AAD=`session_id|sender|receiver|seq|epoch`・Base64 表現）
6. **`S3-Linear`（公開高次元線形パリティ符号）**: $\mathbb{F}_2$ 上の公開 $4 \times 16$ 生成行列 $G$（最小距離 $d_{\min} = 8$、Reed-Muller/Hadamard 系 16 ビット符号）による無ノイズ符号化 $c = m G \pmod 2$
7. **`S3-Noisy`（制御ノイズ付き公開線形符号）**: `S3-Linear` に独立ビット反転ノイズ $\eta \in \{0.0, 0.05, 0.10\}$ を付加（LPN 風構造）

## 3. 認証分離試験仕様（`AUTH-01..08`）
- 対象 3 方式：`CTRL-04`（AES-256-GCM + AAD + リプレイ管理）、`S3-NonceOnly`（平文＋ノンス＋リプレイ管理、MAC なし）、`S3-Checksum`（平文＋CRC32 非暗号チェックサム、鍵・リプレイ管理なし）。
- 各試験 $N = 1,000$ 試行で TAR / FAR・Wilson 95% CI・ゼロ件上界 $p_{\mathrm{upper}} = 1 - 0.05^{1/N}$ を算出。
