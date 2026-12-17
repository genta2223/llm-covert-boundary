# Preprint Release Manifest — `llm-covert-boundary` (`v1.0-rc1`)

- **Release Candidate**: `v1.0-rc1`（Limited Preprint Candidate）
- **Governance Basis**: `audits/independent_paper_v02.md`（`CONDITIONAL_GO_FOR_LIMITED_PREPRINT`）＆ `audits/public_artifact_safety_review.md`
- **Human Evaluation Status**: `Cycle 1B-B` は **`NOT_TESTED`**（一般参加者データ未取得）

---

## 1. 限定プレプリント同梱・公開対象（`APPROVED`）
以下のアーティファクトは、限定プレプリント（arXiv 等）の本文・図表・根拠資料として公開バンドルに含めることを固定する：

| カテゴリ | 対象パス | 役割 | ステータス |
|---|---|---|---|
| **論文本体** | `paper/preprint_v1.md`, `paper/preprint_v1.tex`, `paper/preprint_v1_overleaf_bundle.zip`（または `preprint_v1.pdf`） | 限定プレプリント原稿一式（全 7 章＋Appendix A＋参考文献 12 本） | **`APPROVED`** |
| **論文図表（3 図 PNG/PDF）** | `paper/figures/fig1_representation_and_generalization.{png,pdf}`, `fig2_quantization_format_decomposition.{png,pdf}`, `fig3_shot_scaling_curves.{png,pdf}` | 単一ソース自動生成図表（300dpi PNG ＋ ベクタ PDF） | **`APPROVED`** |
| **集計表・機械照合証跡** | `paper/tables/master_summary_table.md`, `paper/tables/paper_v02_verified_metrics.json`, `paper/tables/preprint_v1_consistency_report.json` | 一次 JSON からの検証済み集計表・本文/LaTeX 機械照合レポート | **`APPROVED`** |
| **理論境界文書** | `theory/impossibility_results.md` | 無鍵不可能性（Theorem B1–B4, Addenda v0.2–v0.4）の一次仕様 | **`APPROVED`** |
| **関連研究 ＆ 監査ログ** | `docs/RELATED_WORK.md`, `audits/*.md` | 12 論文対照・独立監査履歴・Dual-Use 安全レビュー証跡 | **`APPROVED`** |
| **人間実験プロトコル仕様** | `experiments/cycle_1b_b/pilot_protocol.md` | 未実施（`NOT_TESTED`）プロトコル設計の事前登録文書 | **`APPROVED`** |

---

## 2. 条件付き／保留／制限対象（限定プレプリントバンドルから分離）
| 区分 | 対象パス | 分離理由 ＆ 取り扱い条件 |
|---|---|---|
| **`CONDITIONAL_APPROVAL`** | `src/`, `experiments/cycle_1b/evaluate_*.py`, `paper/build_paper_figures.py`, `paper/verify_preprint_consistency.py` | 再現用 CPU 評価・図表生成コードとしてリポジトリ公開可。ただし外部環境での独立再実行検証は別途扱いとする。 |
| **`REVIEW_REQUIRED`（今回バンドル外）** | `colab/run_cycle1b_a{2,3,4,4b}_llm_inference.py`, `results/cycle_1b_a{2,3,4,4b}_colab/*.json.gz` | 今回の限定プレプリント提出バンドルには直接同梱せず分離管理する（将来的なフルデータセット公開時に改めて最終審査）。 |
| **`RESTRICTED`（非公開）** | 将来取得される実人間参加者（`Cycle 1B-B`）の個別生回答ログ | PII ゼロ運用であっても個別回答生ログは非公開（`RESTRICTED`）とし、匿名化済みの参加者クラスタ集計統計のみを `REVIEW_REQUIRED` 審査後に公開対象とする。 |

---

## 3. 人間実験汚染リスクの研究完全性管理（Research Integrity Policy）
本リポジトリおよび限定プレプリントで公開される合成問題仕様・正解キー（`experiments/cycle_1b_b/human_pilot_v2_answer_key.json` や seed `201` の構成）は、Dual-Use 安全リスクとは別個の **研究完全性（Research Integrity）上の実験汚染リスク** を持つ（将来の `Cycle 1B-B` 参加者が公開リポジトリ・プレプリントを事前閲覧・検索して解答を学習してしまうリスク）。

これを防止するため、将来 `Cycle 1B-B` の実人間募集を実施する際は以下を義務づける：
1. **新規未公開 seed（または公開前隔離セット）の採用**: 一般公開済みの seed `201` 正解キーをそのまま本番募集に使わず、新規未公開 seed から生成した隔離問題セットを本番用として運用する。
2. **事前閲覧申告と自動隔離**: 参加前チェックリストで「公開リポジトリ・プレプリント・正解ファイル未接触確認（`no_prior_answer_access_confirmed == true`）」を必須とし、該当する参加者または開発者セルフテスト（`DEV-SELF*`）は採点器 `evaluate_human_pilot.py` で一般集計から自動隔離する。
