# Independent Audit Summary — `INDEPENDENT-PAPER-V01 / G06`

- **Audit ID**: `INDEPENDENT-PAPER-V01 / G06`
- **Target Commit**: `07cc0c8bd66840f41c5aa9ed0dcc7dde52c5a25e` (`Paper v0.1 internal draft & G06 bibliographic fixes`)
- **Overall Verdict**: **`CONDITIONAL_GO_AFTER_V02_REVISION`**
- **`public_artifact_safety`**: **`REVIEW_REQUIRED`**
- **Scope Audited**: `paper/draft_v01.md`、`paper/build_paper_figures.py`、`paper/figures/*`、`paper/tables/master_summary_table.md`、`docs/RELATED_WORK.md`。

---

## 1. 修正要求一覧（`R01`〜`R09` ＋ Section 6 ＋ 図表目視 3 点 ＋ 安全レビュー）
- **`R01`**: $I(M; X) = 4$ bits（一様 16 クラス母集団）と `Task C` 4 クラス限定分布の 2 bits の厳密区別。
- **`R02`**: `REP-2` は固定公開置換であり、未知ランダム置換の識別不能性上限を無条件適用しない旨を明記。
- **`R03`**: Section 2 を `theory/impossibility_results.md`（Addendum v0.2〜v0.4 含む）と厳密整合させ、未導出の KL 帯域上界（`FORMALIZATION_REQUIRED`）を確立済み定理に含めない。
- **`R04`**: 「four orthogonal evaluation axes」を「four complementary evaluation dimensions」へ修正し、認証実験を別実験系列として区別。
- **`R05`, `R06`**: `paper/build_paper_figures.py` のハードコード値（SmolLM2 Strict・`CTRL-06G` 参照値等）を撤廃し、一次 JSON（`cycle1b_a2_raw_integrity_and_sensitivity.json`, `cycle1b_a1r_paired_calibration_results.json` 等）からの真の単一ソース読込へ改修（SmolLM2 Strict `COND-1 = 0.1281` 反映）。
- **`R07`**: Abstract の `COND-4` 全体範囲を `0.0047–0.0516` へ訂正。
- **`R08`**: `Fig 3` で `K=0 (Task Z)` と `K=16, 32 (Task C)` を連続線で結ばず、評価集合の不連続性を明示。
- **`R09`**: 図表における CI `[0, 1]` クリップ／切り詰め処理を図中注記・キャプションに明記。
- **Section 6 全面訂正**: `experiments/cycle_1b_b/` の実ファイル（本試 12 問＋練習 1 問、`B1..B4` 構成、採点器 `evaluate_human_pilot.py`、`Date.now()` 計測等）と一字一句整合させる。
- **図表目視修正 3 点**: Fig 1(a) 凡例重なり解消、Fig 2(a) 数値ラベルとエラーバー重なり解消、Fig 2(b) `45.63 pt` 四捨五入統一・右余白拡大。
- **`docs/RELATED_WORK.md`**: 残存する「2 ファミリー」表記を「3 ファミリー」へ統一。
- **公開アーティファクト安全レビュー**: `audits/public_artifact_safety_review.md` を作成し、カテゴリ別 Dual-Use リスク評価を実施。
