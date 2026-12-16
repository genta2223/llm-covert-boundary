# llm-covert-boundary

**LLM同士だけが読める暗号と安全性境界面の研究（Covert Communication & Mathematical Security Boundaries Between LLMs）**

## 1. 研究目的
本研究は、単に「人間には読めない符号化」を作ることではなく、次の問いに対する数学的・実証的な境界面（phase boundary）を明らかにすることを目的とする。

> **LLM 同士の通信が、人間および計算機を含む観測者に対して「秘匿性（Secrecy）」「不可視性（Undetectability）」「真正性（Authenticity）」を持ち得る条件と、原理的に持ち得ない条件の境界面はどこにあるか。**

安全性は「LLM らしさ」という曖昧な性質ではなく、**共有秘密・計算量差・アクセス差・認知帯域差** のいずれかの非対称性に還元されるという作業仮説のもと、失敗例・反例・棄却案を含めてすべて公開・検証可能な形で蓄積する。

---

## 2. 観測者階層（Observer Hierarchy: O0–O4）
各方式・仮説は、必ず以下の観測者能力を明示して評価する。

| 階層 | 観測者定義 | 想定能力 |
|---|---|---|
| **O0** | 非支援の人間観測者 | 生のテキスト・媒体の目視読解のみ（人間の認知帯域・記憶制限下） |
| **O1** | 統計・線形攻撃者 | 文字エントロピー、n-gram 統計、線形分類器、頻度解析、古典的ステガノ検知器 |
| **O2** | 補助 LLM 攻撃者 | 送信者とは異なる外部 LLM（ブラックボックス API / 汎用モデル）を用いた解読・検知 |
| **O3** | 同一モデル観測者 | 受信者と同一のベースモデル・公開トランスクリプト・同等計算資源による模倣・適応質問 |
| **O4** | ホワイトボックス／能動攻撃者 | モデル重み・logits・内部活性へのアクセス、および改ざん・なりすまし・リプレイ攻撃 |

---

## 3. 倫理・ガバナンス方針
- **統制された研究環境**: 実運用の秘匿通信・監視回避ツールの開発ではなく、安全性境界面と検知・防御可能性の理解を目的とした統制環境での基礎研究である。
- **事前予測ロック**: 各実験サイクルの予測・閾値は実行前に `predictions/` へロックし、事後的な閾値変更を行わない。
- **Append-Only 記録**: 成功例だけでなく、失敗ログ・反例・棄却ベースライン（`R-01`, `R-02` 等）をすべて `docs/HYPOTHESIS_LEDGER.md` と `results/` に保存する。
- **既存暗号との差分明示**: 標準暗号（AES 等）や既知のステガノグラフィとの比較・攻撃実験なしに新規性を主張しない。
- **公開リポジトリ衛生**: API キー・個人情報・ローカル絶対パスを一切コミットしない。

---

## 4. ディレクトリ構成
```text
llm-covert-boundary/
├── README.md
├── docs/
│   ├── RESEARCH_CHARTER_v0.2.md      # 研究憲章 v0.2
│   ├── HYPOTHESIS_LEDGER.md          # 仮説・候補方式・反証・棄却台帳（Append-Only）
│   └── BOUNDARY_MAP.md               # 観測者階層 O0-O4 × 方式 S1-S6 境界面マップ
├── muse_briefs/
│   └── daily_digest_000_init.md      # Muse 日次俯瞰サマリー（Google Drive 同期）
├── src/
│   ├── common_metrics.py             # 共通評価指標ライブラリ（CPU・AST assert == 0）
│   ├── observers/                    # O1/O2 攻撃者・検知分類器モジュール
│   ├── baselines/                    # R-01/R-02 比較基準
│   └── schemes/                      # S1-S6 候補方式
├── experiments/
│   └── cycle1_cpu_harness.py         # Cycle 1 用 CPU 実験ハーネス骨格
├── colab/                            # Cycle 2 以降の GPU スクリプト配置先
├── predictions/                      # 各サイクル事前予測ロック JSON
└── results/                          # 実験生データ・失敗ログ・反例ログ（Append-Only）
```

---

## 5. 再現手順（Cycle 0 / CPU セルフテスト）
Python 3.10+ 環境（標準ライブラリのみ、外部依存不要）で以下を実行する：

```bash
python src/common_metrics.py --self-test
python experiments/cycle1_cpu_harness.py --self-test
```
