# Independent Audit Summary — `INDEPENDENT-CYCLE-1BA4B`

- **Audit ID**: `INDEPENDENT-CYCLE-1BA4B`
- **Target Commit**: `2cb1d80c891bac44cd935143cd9d21035588999a` (`Cycle 1B-A4b Results Commit 2`)
- **Overall Verdict**: **`PASS WITH MINOR CORRECTIONS`**
- **`additional_GPU_execution`**: **`NOT_REQUIRED`**
- **Scope Audited**: Commit 1 不変性・11,520 件完全性・3-way 比較（`T4 fp16` vs `A100-80GB fp16` vs `A100-40GB 4-bit NF4`）・`C1BA4B-P01..P03` 判定・Strict 書式違反内訳。

---

## 1. 確認された強み（PASS 項目）
1. **Commit 分離 ＆ 完全性（`C1BA4B-P01: PASS`）**: Commit 1 固定 4 ファイルおよび過去資産の diff 0、全 `11,520/11,520` 件一致、`NVIDIA A100-SXM4-80GB`・`bs=32`・`oom=0`・`pinned_revision` 一致を確認。
2. **ハードウェア再現性（`C1BA4B-P02: PASS`）**: `T4 fp16` と `A100-80GB fp16` で `COND-1 K=32 Task C`（Regex `0.94375`, Strict `0.8953125`）および `COND-4`（`0.0046875`）の seed 別集計値が差 `0.0000` で一致。
3. **量子化効果の支持（`C1BA4B-P03: PASS_WITH_CAUSAL_LIMITATION`）**: 同一 A100-SXM4 世代比較でも Regex `COND-1 - COND-4` は両者 `+0.70` 以上を維持し、Strict 低下 `-0.5219 [-0.7121, -0.3317]` が再現した。追加の GPU 推論は不要（`NOT_REQUIRED`）。

## 2. 指摘された軽微訂正（3 点）
1. **ハードウェア再現性の正確な表記**: `T4 fp16` vs `A100-80GB fp16` で `COND-2`（`0.2359 -> 0.2328`）・`COND-3`（`0.0703 -> 0.0719`）に微小差があるため、「全出力完全一致」ではなく **「主要評価指標（`COND-1` / `COND-4`, `K=32 Task C`）の seed 別集計値が完全一致（差 `0.0000`）」** と表現を限定すべき。
2. **因果断定の抑制（`C1BA4B-P03: PASS_WITH_CAUSAL_LIMITATION`）**: 「NF4 量子化起因と確定」「分離確定」等の断定語を削除し、GPU 容量（40GB vs 80GB）・実装環境差の完全分離は未実施である旨を明記して、厳密な因果同定とは区別すべき。
3. **Strict 低下 `52.19pt` の原因分解 ＆ セル単体実測値の併記**: `COND-1 K=32 Task C` の Strict 低下 `52.19pt` を **Regex 正答率低下 `6.56pt` ＋ Regex-Strict 乖離拡大 `45.63pt`（低下の約 87.4%）** へ分解し、`COND-1 K=32 Task C` セル単体（640 問）のプレフィックス付加内訳を全条件集計（`63 -> 701`, 11.13 倍）と明確に区別して併記すべき。
