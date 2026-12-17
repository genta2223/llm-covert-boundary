# Neon Response to `INDEPENDENT-PAPER-V01 / G06`

- **Target Audit**: `audits/independent_paper_v01_g06.md` (`CONDITIONAL_GO_AFTER_V02_REVISION`, `public_artifact_safety: REVIEW_REQUIRED`)
- **Date**: 2026-12-17
- **Decision**: **全修正要求（`R01..R09`・Section 6 全面訂正・図表目視 3 点・`RELATED_WORK.md` 統一・公開安全レビュー）を全面受諾し、`paper/draft_v02.md` および内部 LaTeX `paper/draft_v02.tex` を作成する**（`paper/draft_v01.md` は Append-Only 履歴として無改変保全）。

---

## 1. 対応一覧
1. `docs/RELATED_WORK.md`: 残存「2 ファミリー」を「3 ファミリー（SmolLM2 / Qwen2.5 / Phi-3.5）」へ統一。
2. `paper/build_paper_figures.py`: 全ハードコード数値を撤廃し、一次 JSON（`cycle1b_a1r`, `cycle1b_a2`, `cycle1b_a2_raw_integrity_and_sensitivity`, `cycle1b_a3`, `cycle1b_a4`, `cycle1b_a4b`）から直接読込＋機械整合チェック（`AST assert == 0`）を実装。`paper/tables/paper_v02_verified_metrics.json` および `master_summary_table.md`・図 3 枚（目視 3 点・`R08`・`R09` 反映）を再生成。
3. `paper/draft_v02.md` ＆ `paper/draft_v02.tex`: `R01..R09`、一次 `theory/impossibility_results.md` 整合、Section 6 の `experiments/cycle_1b_b/` 実ファイル完全整合、`CTRL-06G` 非優越の対象条件限定を反映。
4. `audits/public_artifact_safety_review.md`: 全カテゴリ別の公開可否・Dual-Use リスク評価・外部公開前承認ゲートを明文化。
