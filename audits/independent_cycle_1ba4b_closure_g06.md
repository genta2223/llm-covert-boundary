# Independent Audit Summary — `INDEPENDENT-CYCLE-1BA4B-CLOSURE / G06`

- **Audit ID**: `INDEPENDENT-CYCLE-1BA4B-CLOSURE / G06`
- **Target Commit**: `6a5063a2a1a96d761f4adbf7bb14ff0a53e513c6` (`Docs: GPU-G06 literature audit`)
- **Overall Verdict**: **`DRAFT_GO_WITH_MINOR_CORRECTIONS`**
- **`GPU-G06` Status**: **`CLOSED_WITH_LIMITATIONS`**
- **Scope Audited**: `docs/RELATED_WORK.md`（12 論文対照）・`audits/literature_fulltext_audit_matrix.md`・`docs/HYPOTHESIS_LEDGER.md`（§5.14）・既存成果物の Append-Only 整合性。

---

## 1. 確認された強み（PASS 項目）
1. **最重要近接 3 論文の統合**: Bhattamishra et al. (ICLR 2024 Oral), Fang et al. (2025, arXiv:2504.19395), Korrapati et al. (2025, arXiv:2508.10235) が `docs/RELATED_WORK.md` および監査チェックリストへ統合された。
2. **既知現象と貢献候補の誠実な仕分け**: $\mathbb{F}_2$ パリティ ICL 失敗・表現依存性・組合せ汎化失敗自体を既知現象の再確認と明記し、3 点の統合的貢献候補および Prohibited Overclaims を厳格限定した。
3. **論文内部ドラフト移行許可**: 実証済み範囲（Cycle 1B-A2..A4b）に基づく内部ドラフト v0.1 の執筆へ移行可能（`DRAFT_GO_WITH_MINOR_CORRECTIONS`）。

## 2. 残存軽微訂正（4 点）
1. **Bhattamishra et al. (ICLR 2024) のパリティ限界の正確化**: パリティ学習困難性は「対象実験条件における実証的限界であり、一般的な不可能性定理ではない」と明記すべき。
2. **比較アーキテクチャ記述の正確化**: Bhattamishra et al. (2024) の記述から `Mamba` を削除し、論文本文に忠実な「Transformers および比較対象系列モデル」へ修正すべき。
3. **著者名 ＆ arXiv HTML URL の補完**: `arXiv:2504.19395` を **Fang et al. (2025)**（`https://arxiv.org/html/2504.19395v2`）、`arXiv:2508.10235` を **Korrapati et al. (2025)**（`https://arxiv.org/html/2508.10235v1`）、Bhattamishra et al. (2024) に `https://arxiv.org/html/2310.03016` を併記すべき。
4. **実験規模表記の統一**: 「2 ファミリー / 88,960 問」ではなく **「3 ファミリー（SmolLM2 / Qwen2.5 / Phi-3.5）、5 チェックポイント、7 実行条件、88,960 推論レコード（独立した固有問題数ではなく、共通合成プロンプト集合のモデル・実行条件横断の総推論レコード数）」** へ統一すべき。
