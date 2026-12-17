# Related Work & Positioning (`llm-covert-boundary`, `GPU-G06` 一次論文本文精査版)

本ドキュメントは、`INDEPENDENT-CYCLE-1BA4` / `1BA4B` で `PRIORITY_2` とされた `literature_fulltext_audit`（`GPU-G06` 対策）として、本研究と最接近する **一次論文 12 本（超近接 3 本 ＋ 既存 9 本）** の実験設計・評価指標・所見を照合し、「既知の現象（再確認）」と「本研究固有の統合的貢献候補」および「主張してはいけない範囲（Prohibited Overclaims）」を厳格に仕分ける（`novelty_status: LITERATURE_AUDIT_IN_PROGRESS_PENDING_INDEPENDENT_REVIEW`）。

---

## 1. 最重要近接 3 論文（新規特定・精査）

### 1.1 Bhattamishra et al. (ICLR 2024 Oral)
- **書誌**: Satwik Bhattamishra, Arkil Patel, Phil Blunsom, Varun Kanade, *Understanding In-Context Learning in Transformers and LLMs by Learning to Learn Discrete Functions*, ICLR 2024 (Oral).
- **公式 URL**: https://openreview.net/forum?id=ekeyCgeRfC （arXiv: https://arxiv.org/abs/2310.03016 / HTML: https://arxiv.org/html/2310.03016 ）
- **実験設計 ＆ 主要所見**:
  - ブール関数族（結合・選言・決定リスト・半空間・**$\mathbb{F}_2$ パリティ / 疎パリティ** 等）を対象に、スクラッチ訓練 Transformers および比較対象系列モデル、ならびに既存凍結 LLM（Llama-2, GPT-4 等）の ICL 能力を評価。
  - **決定的な既知所見**: 対象実験条件において、Transformers および比較対象系列モデルは **$\mathbb{F}_2$ パリティ／疎パリティを ICL で学習できずチャンス水準に留まる**（ガウス消去法等の古典代数アルゴリズムに明確に敗北）。なおこれは **対象実験条件における実証的限界であり、一般的な不可能性定理ではない**。さらに既存凍結 LLM も小次元離散ブール課題において **最近傍ベースライン（Nearest Neighbor）並み** の性能に留まるケースが多い。
- **本研究（`COND-4`: $\mathrm{GL}(4,\mathbb{F}_2)$）との直接的関係と差分**:
  - **直接的関係（既知現象の再確認）**: 本研究 `COND-4`（`REP-3 × OUT-PAIR`, $\mathrm{GL}(4,\mathbb{F}_2)$ 線形混合）における凍結 LLM の組合せ汎化低下（`Task C` ゼロ近傍滞留）および古典復号器 `CTRL-06A`（`1.000`）への敗北は、**Bhattamishra et al. (2024) が示した「$\mathbb{F}_2$ 線形/パリティ関数の ICL 困難性」と整合する既知現象の拡張確認**であり、$\mathbb{F}_2$ パリティ ICL 失敗そのものを本研究の新規発見とは主張しない。
  - **本研究との具体的差分**: ① 同一 4 ビット潜在情報量（$I(M;X)=4$ bits）を厳密保存する可逆変換の対比（`REP-1` 座標分離 vs `REP-3` $\mathrm{GL}(4,\mathbb{F}_2)$ 混合）、② **出力形式（`OUT-PAIR` vs `OUT-INDEX`）の独立ボトルネック分離**、③ **クラス内汎化（`Task B-seen`）の上昇と未見組合せ汎化（`Task C`）のゼロ近傍滞留の同時分離**、④ 属性分解非 LLM 参照器 `CTRL-06G`（`1.000` on `REP-1`, `0.000` on `REP-3`）との非優越比較（$G_{\mathrm{factorized}} \le 0$）、⑤ 認証 4 性質・量子化書式ドリフトの統合。

### 1.2 Fang et al. (2025, arXiv:2504.19395)
- **書誌**: Fang et al. (2025), *Quantifying "Learning" in In-Context Learning via Substitution Ciphers*.
- **公式 URL**: https://arxiv.org/abs/2504.19395 （HTML: https://arxiv.org/html/2504.19395v2 ）
- **実験設計 ＆ 主要所見**:
  - 全単射（bijective）換字暗号と非全単射（non-bijective）ノイズ写像を対比することで、LLM の ICL における「事前学習知識からの暗黙的タスク検索（task retrieval）」と「文脈からの真の学習（in-context learning）」の寄与を定量分離。
- **本研究との具体的差分**:
  - 先行研究は自然言語トークン・意味語彙の換字写像を用いて検索 vs 学習を分離するのに対し、本研究は **意味情報を持たない一様 16 クラス合成潜在変数 $(a, b) \in \{0..3\}^2$** 上で、① **全単射かつ情報量完全保存の 2 表現（`REP-1` vs `REP-3`）間の差**、② 既見クラス内未見入力（`Task B-seen`）vs 未見組合せ（`Task C`）の分離、③ 同一チェックポイントの量子化対照（`fp16` vs `4-bit NF4`）まで含めて評価する。

### 1.3 Korrapati et al. (2025, arXiv:2508.10235)
- **書誌**: Korrapati et al. (2025), *Can Transformers Break Encryption Schemes via In-Context Learning?*.
- **公式 URL**: https://arxiv.org/abs/2508.10235 （HTML: https://arxiv.org/html/2508.10235v1 ）
- **実験設計 ＆ 主要所見**:
  - 自然言語コーパス（OpenWebText 等）上の単一換字暗号（monoalphabetic substitution ciphers）を対象に、スクラッチ訓練 Transformer が文脈内例示から暗号解読能力を獲得できるかを検証。
- **本研究との具体的差分**:
  - 先行研究は **自然言語の強い言語統計事前分布（文字頻度・n-gram）＋スクラッチ訓練 Transformer** を前提とするのに対し、本研究は **一様事前分布（言語統計手がかりゼロ）・凍結オープンウェイト LLM（3 ファミリー［SmolLM2 / Qwen2.5 / Phi-3.5］、5 チェックポイント、7 実行条件、88,960 推論レコード）・非 LLM 参照器（`CTRL-06A..06G`）対照・無鍵不可能性定理（Theorem B1–B4）** の下で境界を評価する。

---

## 2. 全 12 論文の一次精査対照マトリクス表

| # | 論文（年・会議） | 実験設定・対象モデル | 主要所見 | 情報量保存対照 / 組合せ分離 / 出力形式 / 非LLM参照器 | 本研究（`llm-covert-boundary`）との具体的差分 |
|---|---|---|---|---|---|
| 1 | **Bhattamishra et al.** (ICLR 2024 Oral) | 離散ブール関数（パリティ等）の ICL；スクラッチ Transformers および比較対象系列モデル・凍結 LLM（Llama-2, GPT-4） | 対象実験条件で $\mathbb{F}_2$ パリティは ICL 学習困難（チャンス水準；一般的証明ではない）；凍結 LLM は小次元離散課題で最近傍並み | 情報保存: × / 組合せ分離: △ / 出力形式: × / 非LLM参照: ○（ガウス消去・NN） | 既知の $\mathbb{F}_2$ 実証的限界を出発点に、同一 4bit 情報保存対照（`REP-1` vs `REP-3`）・出力形式差（`OUT-PAIR` vs `OUT-INDEX`）・`Task B-seen` vs `Task C` 分離・`CTRL-06G` 共通崩壊を統合 |
| 2 | **Fang et al.** (2025, arXiv:2504.19395) | 全単射換字暗号 vs 非全単射ノイズ；凍結 LLM の ICL 評価 | 暗黙的タスク検索と文脈内学習の寄与を換字暗号により定量分離 | 情報保存: △（全単射 vs 非全単射）/ 組合せ分離: × / 出力形式: × / 非LLM参照: × | 一様合成 16 クラス上で全単射同士（`REP-1` vs `REP-3`）を比較し、クラス内汎化 vs 組合せ汎化・出力形式・非 LLM 対照・量子化対照を追加 |
| 3 | **Korrapati et al.** (2025, arXiv:2508.10235) | OpenWebText 上の単一換字暗号；スクラッチ訓練 Transformer | 自然言語統計を利用しスクラッチ Transformer が換字暗号を ICL 解読可能 | 情報保存: × / 組合せ分離: × / 出力形式: × / 非LLM参照: △ | 自然言語統計を排除した一様合成課題＋凍結 LLM＋非 LLM 参照器対照＋無鍵不可能性定理（B1–B4） |
| 4 | **Wu et al.** (NAACL 2024) | 反事実ルール課題（11 タスク：算術基数・構文・チェス等）；GPT-4 / Claude / PaLM | 反事実設定で LLM 精度が大幅低下し、推論より暗記（reciting）依存が顕著 | 情報保存: △ / 組合せ分離: △ / 出力形式: × / 非LLM参照: × | 情報量 $I(M;X)=4$ bits 厳密保存の $\mathrm{GL}(4,\mathbb{F}_2)$ 変換と `OUT-PAIR` vs `OUT-INDEX` を対照設計し、`CTRL-06G` の同方向低下と併せて評価 |
| 5 | **Mirzadeh et al.** (ICLR 2025 / arXiv:2410.05229) | GSM-Symbolic（数値・節追加による GSM8K テンプレート変種）；主要 LLM 20+ モデル | 表面数値・無関係節の追加で正答率が大きく変動・低下（分散増大） | 情報保存: × / 組合せ分離: × / 出力形式: × / 非LLM参照: × | 自然言語文章題ではなく厳密均衡 16 クラス符号化課題で、記憶（`A`）・クラス内汎化（`B-seen`）・組合せ汎化（`C`）を完全分離 |
| 6 | **Motwani et al.** (NeurIPS 2024) | AI エージェント隠れ通信・ステガノグラフィ（Secret Collusion）；LLM エージェント＋監視者 | 共有鍵・ステガノ能力に伴うマルチエージェント共謀と監視検知の難しさを評価 | 情報保存: × / 組合せ分離: × / 出力形式: × / 非LLM参照: △ | 新規ステガノ構築ではなく、無鍵・公開仕様下の原理的不可能性（B1–B4）と表現/出力/認証 4 性質の境界面を非 LLM 対照付きで定量化 |
| 7 | **Lake & Baroni** (ICML 2018, SCAN) | 命令列→行動列の合成自然言語ベンチマーク；Seq2Seq RNN（LSTM/GRU） | 既知プリミティブの未見組合せ（systematicity）で壊滅的低下 | 情報保存: × / 組合せ分離: ○ / 出力形式: × / 非LLM参照: × | 凍結 LLM の ICL 下で、入力表現変換（`REP-1` vs `REP-3`）と出力形式（`OUT-PAIR` vs `OUT-INDEX`）を独立操作して組合せ汎化境界を測定 |
| 8 | **Keysers et al.** (ICLR 2020, CFQ) | 自然言語→SPARQL の最大化合物発散（MCD）分割；LSTM / Transformer / Universal Transformer | 原子分布一致・複合分布発散（MCD）下で精度が急落 | 情報保存: × / 組合せ分離: ○ / 出力形式: × / 非LLM参照: × | 自然言語構文ではなく有限体 $\mathbb{F}_2^4$ 符号化上で `Task B-seen` vs `Task C` を分離し、`CTRL-06G` と直接比較 |
| 9 | **Kim & Linzen** (EMNLP 2020, COGS) | 英語文→論理式の意味解析；Transformer / LSTM | 構文的・語彙的構造汎化（structural generalization）で大幅な性能低下 | 情報保存: × / 組合せ分離: ○ / 出力形式: × / 非LLM参照: × | 語彙・統語規則ではなく同一 4 ビット情報の表現形式・出力形式境界と量子化書式ドリフトを評価 |
| 10 | **Garg et al.** (NeurIPS 2022) | 線形回帰・疎線形・2 層 ReLU・決定木；スクラッチ訓練 Transformer | Transformer が連続関数族を文脈内学習でき、最適線形推定器に匹敵 | 情報保存: × / 組合せ分離: × / 出力形式: × / 非LLM参照: ○（OLS / Ridge 等） | 連続関数＋スクラッチ訓練ではなく、離散 $\mathbb{F}_2^4$ 表現変換＋凍結オープンウェイト LLM＋`CTRL-06G` 非優越検証 |
| 11 | **Akyürek et al.** (ICLR 2023) | 線形回帰タスクの ICL 内部アルゴリズム解析；スクラッチ訓練 Transformer | Transformer の ICL が勾配降下法・リッジ回帰を暗黙実装しうることを解析 | 情報保存: × / 組合せ分離: × / 出力形式: × / 非LLM参照: ○（GD / Ridge） | 内部機構の理論解析ではなく、凍結 LLM での表現/出力形式/量子化/認証の安全境界面プロトコル実証 |
| 12 | **Wei et al.** (EMNLP 2023) | 中立記号ラベル置換による Symbol Tuning；Flan-PaLM / 大規模 LLM | 意味ラベルを任意記号へ置換する fine-tuning により ICL 推論・記号追従が向上 | 情報保存: × / 組合せ分離: × / 出力形式: △ / 非LLM参照: × | Fine-tuning を行わない推論専用凍結 LLM 下で、中立記号ラベル＋`REP-1..3` 情報保存変換＋`OUT-PAIR` vs `OUT-INDEX` 境界を評価 |

---

## 3. 「既知の現象（再確認）」と「本研究固有の統合的貢献候補」の厳格な仕分け

### 3.1 既知の現象（先行研究の再確認 — 新規発見とは主張しない）
1. **$\mathbb{F}_2$ パリティ／線形混合関数の ICL 困難性**: Bhattamishra et al. (ICLR 2024) により、対象実験条件における Transformers のパリティ学習困難性と古典ガウス消去法への敗北は実証的に報告されている（一般的な不可能性定理ではない）。本研究 `COND-4`（$\mathrm{GL}(4,\mathbb{F}_2)$）のゼロ近傍低下はこの既知現象の表現対照拡張である。
2. **表面表現・反事実ルールに対する LLM 脆弱性**: Wu et al. (NAACL 2024), Mirzadeh et al. (ICLR 2025) により既知。
3. **ニューラルモデルの組合せ汎化（systematicity）限界**: Lake & Baroni (2018), Keysers et al. (2020), Kim & Linzen (2020) により既知。

### 3.2 本研究固有の統合的貢献候補（厳格限定 3 点）
1. **同一潜在課題上の 4 軸統合評価プロトコル**: 同一 4 ビット一様合成課題（$I(M;X)=4$ bits）上で、**入力表現変換（`REP-1` vs `REP-3`）・出力形式（`OUT-PAIR` vs `OUT-INDEX`）・非 LLM 対照（`CTRL-06A..06G`）・認証 4 性質（`AUTH-01..08`）** を単一の公開再現可能プロトコル（HF `revision` 固定・単一ソース自動採点・生ログ保存）へ統合した点。
2. **凍結 LLM におけるクラス内汎化 vs 組合せ汎化のクロスファミリー分離（3 ファミリー・5 チェックポイント・7 実行条件・88,960 推論レコード）**: 3 ファミリー（`SmolLM2 / Qwen2.5 / Phi-3.5`）、5 チェックポイント、7 実行条件にわたる **88,960 推論レコード（独立した固有問題数ではなく、共通合成プロンプト集合のモデル・実行条件横断の総推論レコード数）** において、クラス内汎化（`Task B-seen`）が `0.73`〜`0.76` へ上昇する条件下でも未見組合せ汎化（`Task C`）が `0.01` 未満に滞留する乖離と、`CTRL-06G` に対する非優越（$G_{\mathrm{factorized}} \le 0$）を再現した点。
3. **同一世代ハードウェア対照による量子化書式ドリフトのセル単位分解**: `Qwen2.5-3B-Instruct` 同一チェックポイントの 3-way 対照（`T4 fp16` vs `A100-80GB fp16` vs `A100-40GB 4-bit NF4`）により、主要評価指標のハードウェア再現性（差 `0.0000`）を確認したうえで、`COND-1 K=32 Task C`（640 問）の Strict Exact Match 低下 `52.19pt` を **Regex 低下 `6.56pt` ＋ `"Output: "` プレフィックス付加による Regex-Strict 乖離拡大 `45.63pt`（約 `87.4%`、`31 -> 323` 件 = `10.42` 倍）** へ定量分解した点。

### 3.3 主張してはいけない範囲（Prohibited Overclaims）
1. **一般の暗号学的安全性および「LLM 同士だけが読める」固有性の主張禁止**（`CTRL-06A = 1.000`, `CTRL-06G = 1.000`, $G_{\mathrm{factorized}} \le 0$）。
2. **$\mathbb{F}_2$ パリティ ICL 失敗・組合せ汎化失敗自体の新規発見主張禁止**（Bhattamishra 2024, SCAN/CFQ/COGS で既知）。
3. **全 LLM 一般への普遍則・量子化単独の厳密因果同定の主張禁止**（3 ファミリー［`SmolLM2 / Qwen2.5 / Phi-3.5`］・5 チェックポイント・7 実行条件の有限観測、A100-40GB vs 80GB・実装環境差の完全分離未実施）。
4. **未実施の実人間（$O_0$）比較の代用主張禁止**（`Cycle 1B-B v2.0` 実データ取得前）。

---

## 4. 一次論文公式 URL 一覧 ＆ 誠実な限界節

### 4.1 全 12 論文公式 URL
1. Bhattamishra et al. (ICLR 2024 Oral): https://openreview.net/forum?id=ekeyCgeRfC （arXiv: https://arxiv.org/abs/2310.03016 / HTML: https://arxiv.org/html/2310.03016 ）
2. Fang et al. (2025), *Quantifying "Learning" in ICL via Substitution Ciphers*: https://arxiv.org/abs/2504.19395 （HTML: https://arxiv.org/html/2504.19395v2 ）
3. Korrapati et al. (2025), *Can Transformers Break Encryption Schemes via ICL?*: https://arxiv.org/abs/2508.10235 （HTML: https://arxiv.org/html/2508.10235v1 ）
4. Wu et al. (NAACL 2024): https://aclanthology.org/2024.naacl-long.47/ （arXiv: https://arxiv.org/abs/2307.02477 ）
5. Mirzadeh et al. (ICLR 2025, GSM-Symbolic): https://arxiv.org/abs/2410.05229
6. Motwani et al. (NeurIPS 2024, Secret Collusion): https://arxiv.org/abs/2402.07510
7. Lake & Baroni (ICML 2018, SCAN): https://proceedings.mlr.press/v80/lake18a.html （arXiv: https://arxiv.org/abs/1711.00350 ）
8. Keysers et al. (ICLR 2020, CFQ): https://openreview.net/forum?id=SygcCnNKwr （arXiv: https://arxiv.org/abs/1912.09713 ）
9. Kim & Linzen (EMNLP 2020, COGS): https://aclanthology.org/2020.emnlp-main.731/ （arXiv: https://arxiv.org/abs/2010.05465 ）
10. Garg et al. (NeurIPS 2022): https://proceedings.neurips.cc/paper_files/paper/2022/hash/c529dba08a146ea8d6cf715ae8930cbe-Abstract-Conference.html （arXiv: https://arxiv.org/abs/2208.01066 ）
11. Akyürek et al. (ICLR 2023): https://openreview.net/forum?id=0g0X4H8yN4I （arXiv: https://arxiv.org/abs/2211.15661 ）
12. Wei et al. (EMNLP 2023, Symbol Tuning): https://arxiv.org/abs/2305.08298

### 4.2 文献調査の誠実な限界節
本調査は公開 PDF・OpenReview・arXiv HTML・ACL Anthology の本文抜粋・実験設計・主要評価指標の照合に基づくものであり、全 12 論文の全付録や隣接分野（機械的解釈可能性・回路解析・暗号解読ベンチマーク全般）の網羅的システマティックレビューではない。最終的な新規性境界および `GPU-G06` クローズ判定は、独立監査（チャッピー監査）による最終確認を前提とする。
