# Independent Audit Summary — `INDEPENDENT-PAPER-V02`

- **Audit ID**: `INDEPENDENT-PAPER-V02`
- **Target Commit**: `f39452e58d15411714d318b70256a71da6e2adca` (`Paper v0.2 revision`)
- **Overall Verdict**: **`CONDITIONAL_GO_FOR_LIMITED_PREPRINT`**
- **Scope Audited**: `paper/draft_v02.md`, `paper/draft_v02.tex`, `paper/build_paper_figures.py`, `paper/tables/paper_v02_verified_metrics.json`, `paper/figures/*`, `audits/public_artifact_safety_review.md`。

---

## 1. 確認された強み（PASS 項目）
1. **`R01`〜`R09` ＆ Section 6 完全整合**: 情報量区別、固定置換 `REP-2`、一次 `theory/impossibility_results.md` 整合、真の単一ソース図表生成（`mechanical_checks_pass: true`）、SmolLM2 Strict `0.1281` / `0.0469`、`CTRL-06G` `COND-4 B-seen = 0.2714`、`Fig 3` 不連続描画、`Cycle 1B-B` v2.0 実ファイル整合を確認。
2. **公開安全レビューの整備**: `audits/public_artifact_safety_review.md` によりカテゴリ別 Dual-Use リスク評価が明文化された。

## 2. 限定プレプリント（`v1.0-rc1`）公開前の最終条件 5 点
1. **理論上の微修正**: Section 2 の $H(X) = 9$ bits 導出箇所に **nuisance bits の独立一様性（independent uniform nuisance bits）** の仮定を明記すること。
2. **Abstract 表現の厳密化**: 4-bit NF4 量子化に伴う Strict 低下（`-52.19pt`）を量子化単独の因果効果と断定せず、「同一 A100-SXM4 世代対照下で NF4 量子化条件に伴う書式遵守劣化が観測された（ただし GPU 容量 40GB vs 80GB・実装環境差の完全分離は未実施）」と留保付き表現に揃えること。
3. **フル版 LaTeX ＆ 自動機械照合**: `preprint_v1.md` と 1 対 1 対応するフル版 `preprint_v1.tex`（全 7 章＋Appendix A 全行＋3 図＋参考文献 12 本）を作成し、`paper/verify_preprint_consistency.py` で JSON・Markdown・LaTeX の機械照合レポートを生成すること。
4. **公開アーティファクト一覧固定 ＆ 人間実験汚染管理**: `paper/PREPRINT_RELEASE_MANIFEST.md` で限定プレプリント同梱物（`APPROVED`）と分離対象（`CONDITIONAL_APPROVAL` / `REVIEW_REQUIRED` / `RESTRICTED`）を固定し、人間実験汚染リスク（Research Integrity）の管理方針を明記すること。
5. **PDF ビルド（または Overleaf バンドル）**: ローカル LaTeX エンジンで `preprint_v1.pdf` をビルド確認（エンジン不在時は Overleaf 自己完結バンドル `.zip` を生成）すること。
