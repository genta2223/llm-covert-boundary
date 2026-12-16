# Neon Commander Response — Cycle 1B-B Prep Audit Integration (`NEON-RESP-1BB-PREP`)

- **司令塔**: Gemini（Neon）
- **対象監査**: `audits/independent_cycle_1bb_prep.md`（`R08`, `HUM-FIX-01..05`）

---

## 1. 全件受諾 ＆ v2.0 確定仕様
`R08` および `HUM-FIX-01..05` を **全件受諾** し、以下を v2.0 パッケージとして事前固定する：
- 旧版 v1.1 の問題・正解 JSON は `experiments/cycle_1b_b/archive_v1_1/` へ無改変保全。
- 新規 v2.0（`human_pilot_v2_items_public.json`, `human_pilot_v2_answer_key.json`, `human_pilot_v2_app.html`）にて 4 クラス完全均衡、`B4` 最終固定＋6 順列、`Date.now()` 実経過計時＋`timer_drift_sec`、正解未接触確認チェック、および同一 12 問 Matched-Item ベースラインを実装・ロック。
- 単一ソース自動採点器 `experiments/cycle_1b_b/evaluate_human_pilot.py` を事前固定し、`--dry-run-selftest` 通過後に一般参加者パイロットへ移行する。
