# Cycle 1B-A2 Protocol — Existing Open-Weight LLM Inference-Only Evaluation

## 1. 対象モデル ＆ 推論専用規約（`GPU-INFERENCE`）
- **対象 2 モデル**（Hugging Face トークン不要・重み完全固定・学習/LoRA/勾配更新ゼロ）：
  1. `Qwen/Qwen2.5-1.5B-Instruct`
  2. `HuggingFaceTB/SmolLM2-1.7B-Instruct`
- **固定推論設定**: `torch.float16`, `model.eval()`, `torch.no_grad()`, `do_sample=False`（貪欲復号）, `max_new_tokens=16`, `batch_size=32`（OOM 時のみ自動 `16` フォールバック）。

## 2. 事前固定 4 有効条件（`R06`）
Cycle 1B-A1R（Commit `ae7ccc9`）と**完全に同一の 10 シード潜在分割**（`seeds = [201..210]`）を使用：
- **`COND-1`**: `REP-1 × OUT-PAIR`（出力形式 `A=<0..3>, B=<0..3>`）
- **`COND-2`**: `REP-1 × OUT-INDEX`（出力形式 `C00..C15`）
- **`COND-3`**: `REP-2 × OUT-NOMINAL`（出力形式 `C00..C15`、固定置換・`R01` 留保明記）
- **`COND-4`**: `REP-3 × OUT-PAIR`（出力形式 `A=<0..3>, B=<0..3>`）

## 3. 評価件数 ＆ 二重計上禁止（`R04`）
- **`K = 0`**: 主要評価は **`Task Z`**（64 件/seed = 16 クラス × 各 4 件）のみ。うちホールドアウト 4 ペア相当の 16 件には `is_c_subset = true` をタグ付けし、補助表示しても `Task Z` との二重集計を禁止する（`Task A = NOT_APPLICABLE`）。
- **`K in {8, 16, 32}`**:
  - `Task C`: **64 件/seed**（4 ホールドアウトペア × 全 16 インスタンス → 10 seed で 640 件/条件）
  - `Task B-seen`: **32 件/seed**（既見クラスから均衡抽出 → 10 seed で 320 件/条件）
  - `Task A`: **`min(K, 16)` 件/seed**（例示済み記憶対照）

## 4. 統計単位・汚染防止・監査可能性（`R05, R07, R09`）
- **主要統計単位（`R05`）**: 10 seed 単位の対応差（mean ± std, 95% t 信頼区間 $df=9$）を主要統計とし、40 潜在ペアを 40 独立構造とはみなさない。
- **プロンプト汚染防止（`R09`）**: システム／ユーザープロンプトに `REP-1/2/3`・`Task C`・`GF(2)`・プロジェクト名・正解規則を一切含めない。また、公開リポジトリ上の固定合成ベンチマークへの将来の事前接触可能性を明記し、外部ツール・研究会話から完全分離して実行する。
- **実行時整合検証（`R07`）**: Colab 推論スクリプトは開始時に `cycle1b_a2_eval_manifest.json` と `cycle1b_a2_prompts_compact.json.gz` の SHA-256 を検証し、不一致時は即停止する。全件の生回答・実モデルトークナイザトークン数・HF revision hash を完全保存する（`C1-PROP-08`）。
