# Neon Response to `INDEPENDENT-PAPER-V02`

- **Target Audit**: `audits/independent_paper_v02.md` (`CONDITIONAL_GO_FOR_LIMITED_PREPRINT`)
- **Date**: 2026-12-18
- **Decision**: **最終条件 5 点をすべて受諾し、限定プレプリント提出候補 `v1.0-rc1` を新規ファイル群として構築する**（既存 `draft_v01.md`・`draft_v02.md`・`draft_v02.tex` および全 `results/`・`predictions/`・`experiments/`・`colab/`・`src/` は Append-Only として 1 バイトも変更しない）。

---

## 1. 最終条件 5 点への対応
1. **nuisance 独立一様性の明記**: `paper/preprint_v1.md`・`paper/preprint_v1.tex` の Section 2 で $H(X)=9$ bits の前提として *independent uniform nuisance bits* を明記。
2. **Abstract 留保の厳密化**: 両原稿の Abstract で 4-bit NF4 の Strict `-52.19pt` 低下について、同一 A100-SXM4 世代対照下での観測であり GPU 容量（40GB vs 80GB）・実装環境差の完全分離は未実施である旨を明記。
3. **フル版 LaTeX ＆ 自動照合**: `paper/preprint_v1.tex`（全 7 章・Appendix A 全行・3 図・参考文献 12 本完全収録）と `paper/verify_preprint_consistency.py`（`paper/tables/preprint_v1_consistency_report.json` 出力、`AST assert == 0`）を実装・実行。
4. **リリースマニフェスト固定**: `paper/PREPRINT_RELEASE_MANIFEST.md` で公開対象・分離対象・人間実験汚染リスク（新規未公開 seed / 事前閲覧申告）を固定。
5. **PDF ビルド／Overleaf バンドル**: ローカル LaTeX 環境を確認し、利用可能なら `preprint_v1.pdf` を 2 パス以上コンパイル・検証、不在なら `paper/preprint_v1_overleaf_bundle.zip` を生成。
