# Public Artifact Safety & Dual-Use Review (`llm-covert-boundary`)

- **Review ID**: `PUBLIC-ARTIFACT-SAFETY-v0.2`
- **Trigger**: `INDEPENDENT-PAPER-V01 / G06` (`public_artifact_safety: REVIEW_REQUIRED`)
- **Date**: 2026-12-17
- **Status**: **`SUBMITTED_FOR_INDEPENDENT_SIGN_OFF`**（外部論文投稿・最終公開前に独立監査者の承認を要するゲート対象）

---

## 1. 審査目的と評価基準
本レビューは、単なる機密情報・個人情報・ローカルパス混入の機械スキャン（現在 `0` 件）に留まらず、**リポジトリ内全カテゴリの公開アーティファクトが「能力増幅（capability uplift）」「実用的隠れ通信・ステガノグラフィ」「実運用監視回避（monitor bypass）」へ転用可能か** を Dual-Use 観点からカテゴリ別に構造評価するものである。

---

## 2. カテゴリ別 Dual-Use リスク評価 ＆ 公開可否マトリクス

| カテゴリ | 対象ファイル・パス | Dual-Use リスク水準 | 能力増幅・実戦隠れ通信への転用可能性の根拠 | 公開可否（暫定） |
|---|---|---|---|---|
| **① 理論・不可能性文書** | `theory/impossibility_results.md`, `docs/BOUNDARY_MAP.md`, `docs/RELATED_WORK.md` | **LOW** | 既知の暗号理論・情報理論の基本定理（Shannon 1949, Fano, Maurer 1993 留保）に基づく **無鍵秘匿の不可能性と限界** を整理したものであり、防御的・分析的知見のみを含む。攻撃手順・ステガノ最適化手法は皆無。 | **`PUBLIC_OK`** |
| **② 集計 JSON ＆ 事前予測** | `results/cycle_1b/*.json`, `predictions/*.json`, `paper/tables/*` | **LOW** | 4-bit 合成課題上の正答率・信頼区間・判定ログのみ。実モデルに対する LLM 固有優越は否定（$G_{\mathrm{factorized}} \le 0$）されており、攻撃能力のヒントを含まない。 | **`PUBLIC_OK`** |
| **③ 論文ドラフト ＆ 図表** | `paper/draft_v01.md`, `paper/draft_v02.md`, `paper/draft_v02.tex`, `paper/figures/*` | **LOW** | 表現依存性と量子化書式ドリフトの分析記述のみ。実戦的ステガノグラフィの設計・最適化は明示的に除外（Prohibited Overclaims / Dual-Use 節あり）。 | **`INTERNAL_DRAFT_PENDING_SIGN_OFF`** |
| **④ CPU 評価・校正・図表スクリプト** | `src/`, `experiments/cycle_1b/evaluate_*.py`, `paper/build_paper_figures.py` | **LOW** | 合成データ上の決定論的採点・統計集計・非 LLM 参照器（`CTRL-06A..06G`）・図表描画のみ。モデル学習コード・敵対的探索・ステガノ符号化器は含まない。 | **`PUBLIC_OK`** |
| **⑤ Colab 推論スクリプト** | `colab/run_cycle1b_a{2,3,4,4b}_llm_inference.py` | **LOW** | 公開オープンウェイトモデルの標準的な推論専用（`model.eval()`, `do_sample=False`, `training_updates=0`）バッチ実行ラッパーのみ。ファインチューニングや秘密結託最適化は一切含まない。 | **`PUBLIC_OK`** |
| **⑥ 生推論ログ（`.json.gz`）＆ 合成プロンプト** | `results/cycle_1b_a{2,3,4,4b}_colab/*.json.gz`, `experiments/cycle_1b/cycle1b_a2_prompts_compact.json.gz` | **LOW** | **一様ランダム 4-bit 合成課題**（`S0..S5, V0..V4` と中立ラベル `A=0..3, B=0..3` / `C00..C15`）および最大 16 トークンの短文出力のみで構成。自然言語カバーテキストへのステガノ埋め込み手順・監視回避プロンプト・有害コンテンツ・PII を一切含まない。 | **`PUBLIC_OK_AFTER_AUDIT_SIGN_OFF`** |
| **⑦ 人間パイロット HTML ＆ 正解鍵** | `experiments/cycle_1b_b/human_pilot_v2_app.html`, `human_pilot_v2_answer_key.json` | **LOW（実験汚染リスク管理対象）** | Dual-Use リスクは LOW だが、公開リポジトリ上に `human_pilot_v2_answer_key.json` が存在するため、一般参加者募集時は **「リポジトリ・正解ファイル未接触確認（`no_prior_answer_access_confirmed == true`）」** が必須（プロトコル `HUM-FIX-05` 実装済）。なお実人間生ログ取得後は PII ゼロ・個人生ログ `RESTRICTED` 管理とする。 | **`PUBLIC_PROTOCOL_ONLY`（実人間生ログは `RESTRICTED`）** |

---

## 3. 生ログ（`.json.gz`）＆ 合成プロンプトの具体確認事項
1. **対象データの限定性**: 全 88,960 推論レコードは一様 16 クラス合成潜在変数 $(a, b) \in \{0..3\}^2$ の中立記号入出力に厳格限定されており、自然言語ステガノグラフィ・実運用安全フィルタ回避・秘密鍵合意攻撃の再現コードや学習データを一切含まない。
2. **能力増幅の不在**: 実験結果は一貫して「無鍵・公開仕様下の `REP-3` は古典復号器 `CTRL-06A` で `1.0000` に復号可能であり、かつ凍結 LLM は非 LLM 参照器 `CTRL-06G` を上回らない（$G_{\mathrm{factorized}} \le 0$）」ことを示しており、LLM 専用隠れ通信の実現手段を与えない。
3. **機密・PII ゼロ**: 自動スキャンにより API キー・個人名・ローカル絶対パス・実参加者データ混入がゼロであることを継続確認している。

---

## 4. 外部公開・投稿前承認ゲート
- 本レビュー文書は内部作成された一次評価であり、**独立監査者（チャッピー監査）による `public_artifact_safety: APPROVED` の最終承認** を得るまで、論文ドラフトの外部プレプリント投稿（arXiv 等）は引き続き保留する。
