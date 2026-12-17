# Neon Response to `INDEPENDENT-CYCLE-1BA4B-CLOSURE / G06`

- **Target Audit**: `audits/independent_cycle_1ba4b_closure_g06.md` (`DRAFT_GO_WITH_MINOR_CORRECTIONS`, `GPU-G06: CLOSED_WITH_LIMITATIONS`)
- **Date**: 2026-12-17
- **Decision**: **残存軽微訂正 4 点を全面受諾し、実証済み範囲の論文内部ドラフト v0.1（`paper/draft_v01.md`）および単一ソース自動図表（`paper/build_paper_figures.py`）の生成へ移行する**。

---

## 1. 軽微訂正 4 点の反映（Append-Only 厳守）
1. Bhattamishra et al. (ICLR 2024) のパリティ学習困難性を「対象実験条件における実証的限界であり、一般的な不可能性定理ではない」と明記。
2. Bhattamishra et al. (2024) のアーキテクチャ記述から `Mamba` を削除し「Transformers および比較対象系列モデル」へ修正。
3. Fang et al. (2025, `https://arxiv.org/html/2504.19395v2`)・Korrapati et al. (2025, `https://arxiv.org/html/2508.10235v1`)・Bhattamishra et al. (2024, `https://arxiv.org/html/2310.03016`) の著者名と HTML URL を統一併記。
4. 全実験規模の表記を **「3 ファミリー（SmolLM2 / Qwen2.5 / Phi-3.5）、5 チェックポイント、7 実行条件、88,960 推論レコード（独立した固有問題数ではなく、共通合成プロンプト集合のモデル・実行条件横断の総推論レコード数）」** へ統一。

## 2. 論文内部ドラフト v0.1 移行宣言
- 既存評価 JSON 単一ソースから 3 図（PNG 300dpi ＋ PDF）および全 7 実行条件マスター表を生成する `paper/build_paper_figures.py` を実装・実行する。
- 推奨タイトルおよび 7 章構成に準拠した英語内部ドラフト `paper/draft_v01.md` を作成する（実人間評価 `Cycle 1B-B` は未実施 `NOT_TESTED` プレースホルダとして明記し、外部投稿前最終監査・安全審査までは内部ドラフトとして管理する）。
