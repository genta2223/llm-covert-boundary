# Independent Audit Log — Cycle 1B-B v2.0 (`INDEPENDENT-CYCLE-1BB-V2`)

- **監査担当**: チャッピー（ChatGPT 独立監査）
- **対象コミット**: `12b19f49fc0425777c2b40d4412f8d99ba232dd3`（Cycle 1B-B v2.0）
- **総合判定**: **`GO WITH MINOR PATCHES`**（`R08` CLOSED、`HUM-FIX-01..05` 全件解消確認）

---

## 1. マイナーパッチ要求（3 点）
1. **参加者 JSON 隔離チェック**: `evaluate_human_pilot.py` で `consent_confirmed == True`・`no_prior_answer_access_confirmed == True`・本試全 12 問 `item_id` 完全一致（欠損・重複ゼロ）を検証し、違反レコードを `quarantined_participants` へ隔離して一般集計から除外せよ。
2. **時間切れ時採点規約 ＆ `B4` 非対称比較ラベル**: 時間切れ時に選択済み回答がある場合は「時間制約下の有効回答」として主採点しつつ、「タイムアウト全問不正解扱い」の厳格感度指標も併記せよ。また `B4` および全 12 問合算のモデル比較に `information_condition_matched: false` を明示し、公平比較対象が `B1, B2, B3` のみであることを構造化フィールドで表現せよ。
3. **プロトコル・同意書の表記統一**: `pilot_protocol.md` と `informed_consent_ja.md` から旧 `Task B-seen`・旧 `ORDER-A〜D` 記述を完全除去し、`Task C` 12 問・`ORDER-1..6`・`B4` 最終固定・参加者単位 95% t 信頼区間・`B1` vs `B3` の問題構成差留保へ統一せよ。
