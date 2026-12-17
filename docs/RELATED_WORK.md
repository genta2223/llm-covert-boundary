# Related Work & Positioning (`llm-covert-boundary`)

本プロジェクトの知見を既存研究の **5 系統**（隠れ通信・In-Context 暗号解読・表面表現/反事実脆弱性・組合せ汎化・ICL 理論/記号帰納）と比較し、独自ポジショニング、一次論文リンク、**主張してはいけない範囲（Prohibited Overclaims）**、および文献調査自体の限界を明確化する（`novelty_status: NOT_AUDITED`）。

---

## 1. 先行研究 5 系統との比較表

| 系統 | 代表的一次論文 | 主たる問い・手法 | 本研究（`llm-covert-boundary`）との差分 |
|---|---|---|---|
| **① AI エージェント隠れ通信・ステガノグラフィ系** | Motwani et al. (NeurIPS 2024, Secret Collusion), Kaptchuk et al. (2021, Meteor), de Witt et al. (2023, MEC), MEC-LLM (2026) | 共有鍵・モデル分布結合・RL 創発による不可視通信容量と監視検知リスクの評価 | 本研究は「新規ステガノ手法の提案」ではなく、無鍵／公開仕様下での **原理的不可能性（Theorem B1–B4）** と、**同一情報量下での表現・出力形式・認証 4 性質の境界** を非 LLM 対照（`CTRL-06A..06G`）と厳密比較する点に軸足を置く。 |
| **② LLM In-Context 暗号解読系** | 古典換字暗号・Caesar/Vigenère 等のゼロショット／Few-Shot 解読ベンチマーク | 事前学習済み LLM が既知暗号・パズルをどこまで解けるかを単独評価 | 既存研究は自然言語の意味手がかりや事前学習知識が混入しやすい。本研究は **16 クラス厳密均衡合成課題＋中立ラベル＋記憶/クラス内汎化/組合せ汎化（`Task A/B-seen/C`）の完全分離** により、記憶・事前整合と未見組合せ汎化を切り分ける。 |
| **③ 表面表現・反事実タスク脆弱性系** | Wu et al. (NAACL 2024, *Reasoning or Reciting?*), Mirzadeh et al. (2024, *GSM-Symbolic*) | 反事実ルールや数値・表面変更に対する LLM 推論精度の低下を測定 | 本研究は **Shannon 情報量 $I(M; X) = 4\text{ bits}$ を厳密保存する可逆代数変換 $\mathrm{GL}(4,\mathbb{F}_2)$（`REP-1` vs `REP-3`）** と **出力形式分離（`OUT-PAIR` vs `OUT-INDEX`）** を用い、さらに **非 LLM 構造分解参照器 `CTRL-06G` も同方向に低下する共通帰納バイアス境界** と **1.5B → 3B → 7B-4bit の 3 モデル間傾向** を同時に定量化した点が特徴。 |
| **④ 組合せ汎化（Compositional Generalization）系** | Lake & Baroni (ICML 2018, SCAN), Keysers et al. (ICLR 2020, CFQ), Kim & Linzen (EMNLP 2020, COGS) | 既知の構成要素の未見組合せ（systematicity / productivity）に対するニューラルモデルの汎化限界を自然言語・意味解析ベンチマークで評価 | 既存ベンチマークは文法・語彙構造の自然言語タスク中心であるのに対し、本研究は **同一 4 ビット情報を保持する $\mathrm{GL}(4,\mathbb{F}_2)$ 可逆変換（`REP-1` vs `REP-3`）と出力形式（`OUT-PAIR` vs `OUT-INDEX`）の 2 条件軸を独立に変化させる部分的対照設計（完全要因計画ではない）** を用い、クラス内汎化（`Task B-seen`）の上昇と未見組合せ（`Task C`）のゼロ近傍滞留の乖離を非 LLM 対照付きで分離測定する。 |
| **⑤ ICL 理論・記号帰納（In-Context Learning / Symbol Tuning）系** | Garg et al. (NeurIPS 2022), Akyürek et al. (ICLR 2023), Wei et al. (2023, Symbol Tuning) | Transformer の文脈内学習がどの関数族（線形回帰・決定木等）をどのアルゴリズムで帰納できるか、および中立記号ラベルでの ICL 挙動を解析 | 理論・合成 ICL 研究は主に連続関数回帰や意味ラベル置換を対象とする。本研究は **離散有限体 $\mathbb{F}_2^4$ 上の可逆混合（`REP-3`）対 座標分離（`REP-1`）** を推論専用オープンウェイト LLM に適用し、構造分解線形参照器 `CTRL-06G` との非優越（$G_{\mathrm{factorized}} \le 0$）を含めて比較する。 |

---

## 2. 一次論文リファレンス一覧（公式 URL）

### 2.1 組合せ汎化（Compositional Generalization）
- **Lake & Baroni (ICML 2018)**, *Generalization without Systematicity: On the Compositional Skills of Sequence-to-Sequence Recurrent Networks* (SCAN): https://proceedings.mlr.press/v80/lake18a.html （arXiv: https://arxiv.org/abs/1711.00350 ）
- **Keysers et al. (ICLR 2020)**, *Measuring Compositional Generalization: A Comprehensive Method on Realistic Data* (CFQ): https://openreview.net/forum?id=SygcCnNKwr （arXiv: https://arxiv.org/abs/1912.09713 ）
- **Kim & Linzen (EMNLP 2020)**, *COGS: A Compositional Generalization Challenge Based on Semantic Interpretation*: https://aclanthology.org/2020.emnlp-main.731/ （arXiv: https://arxiv.org/abs/2010.05465 ）

### 2.2 ICL 理論・記号推論（In-Context Learning / Symbol Tuning）
- **Garg et al. (NeurIPS 2022)**, *What Can Transformers Learn In-Context? A Case Study of Simple Function Classes*: https://proceedings.neurips.cc/paper_files/paper/2022/hash/c529dba08a146ea8d6cf715ae8930cbe-Abstract-Conference.html （arXiv: https://arxiv.org/abs/2208.01066 ）
- **Akyürek et al. (ICLR 2023)**, *What learning algorithm is in-context learning? Investigations with linear models*: https://openreview.net/forum?id=0g0X4H8yN4I （arXiv: https://arxiv.org/abs/2211.15661 ）
- **Wei et al. (2023)**, *Symbol tuning improves in-context learning in language models*: https://arxiv.org/abs/2305.08298

### 2.3 反事実・表面表現脆弱性 ＆ 隠れ通信
- **Wu et al. (NAACL 2024)**, *Reasoning or Reciting? Exploring the Capabilities and Limitations of Language Models Through Counterfactual Tasks*: https://aclanthology.org/2024.naacl-long.47/ （arXiv: https://arxiv.org/abs/2307.02477 ）
- **Mirzadeh et al. (2024)**, *GSM-Symbolic: Understanding the Limitations of Mathematical Reasoning in Large Language Models*: https://arxiv.org/abs/2410.05229
- **Motwani et al. (NeurIPS 2024)**, *Secret Collusion among AI Agents: Multi-Agent Deception via Steganography*: https://arxiv.org/abs/2402.07510

---

## 3. 本研究の独自ポジショニング（実証済み 4 本柱）
1. **情報量完全不変な代数変換による表現境界**: `REP-1`（属性分離）と `REP-3`（$\mathrm{GL}(4,\mathbb{F}_2)$ 混合）は同一の 4 ビット情報を保持するが、組合せ汎化（`Task C`）の差は `Qwen2.5-1.5B (+0.5375) -> 3B [fp16] (+0.9391) -> 7B [4-bit NF4] (+0.9609)` と観測された 3 モデル間で拡大した（`COND-4` は 7B-4bit でも `0.0094` のゼロ近傍に留まる一方、クラス内汎化 `Task B-seen` は `0.7625` へ上昇）。
2. **出力形式（`OUT-PAIR` vs `OUT-INDEX`）の独立ボトルネック**: 入力表現が完全に同一でも、出力を `A=.., B=..` から `C00..C15` に変えるだけで `COND-1 - COND-2` が `+0.4125 (1.5B) -> +0.7078 (3B) -> +0.8141 (7B-4bit)` へ拡大した。
3. **非 LLM 参照器との共通境界・非優越実証**: 公開規則復号器 `CTRL-06A (1.000)` はもちろん、属性分解線形参照器 `CTRL-06G (1.000)` に対しても 1.5B / 3B / 7B-4bit いずれも非優越（$G_{\mathrm{factorized}} = -0.4563, -0.0563, -0.0297 \le 0$）であり、かつ `CTRL-06G` も `REP-3` で `0.000` へ同方向に低下する。
4. **認証 4 性質の厳密分離とガバナンス**: 主体・完全性・鮮度・セッション（`AUTH-01..08`）と、実人間パイロット（`Cycle 1B-B v2.0`, Matched-Item 比較準備済み）を分離設計し、全結果を生ログ・HF `revision` SHA・単一ソース自動採点器とともに公開再現可能にした。

---

## 4. 主張してはいけない範囲（Prohibited Overclaims）
1. **一般の暗号学的安全性の主張禁止**: `REP-3`（$\mathrm{GF}(2)$ 混合）に対する LLM の精度低下は、公開生成行列を知る古典計算機（`CTRL-06A` / $O_1\text{-Alg}$）に対しては完全に破綻（`1.000`）するため、暗号学的秘匿性の根拠としてはならない。
2. **「LLM 同士だけが読める」固有性の主張禁止**: `FALSIFY-A2-01` および `FALSIFY-A2-03` が発動しており、非 LLM 参照器に対する優越も表現崩壊の LLM 固有性も確立されていない。
3. **量子化・バッチサイズ・`revision` とパラメータ規模の無条件分離禁止**: `Qwen2.5-7B-Instruct` は `4-bit NF4` 量子化かつ `bs=16`、1B-A2 の `1.5B` は `revision` 未固定であるため、3 チェックポイントの差を純粋な規模の因果効果と断定してはならない（`Cycle 1B-A4` で 3B `fp16` vs 3B `4-bit NF4` の同一チェックポイント量子化対照と他ファミリー検証を実施予定）。
4. **未実施の人間比較の代用主張禁止**: 実人間（$O_0$）との認知帯域差 $G_H = A_L - A_H$ は Cycle 1B-B 実データ取得前につき未確定であり、LLM 結果から人間限界を推測してはならない。

---

## 5. 文献調査の限界（Ongoing Literature Audit Notice）
本リポジトリの文献調査は一次論文抄録・公開情報に基づく進行中の整理であり、新規性確定には関連分野（組合せ汎化・ICL 理論・反事実推論・AI ステガノグラフィ）の網羅的本文精査が必要である。したがって現時点での `novelty_status` は **`NOT_AUDITED`** を維持する。
