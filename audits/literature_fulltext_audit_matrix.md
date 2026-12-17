# Literature Full-Text Audit Matrix (`GPU-G06` 対策証跡)

- **Audit Target**: `docs/RELATED_WORK.md`（12 論文対照・超近接 3 本新規統合）
- **Date**: 2026-12-17
- **Status**: `CLOSED_WITH_LIMITATIONS`（`INDEPENDENT-CYCLE-1BA4B-CLOSURE / G06` 残存訂正 4 点反映済）

---

## 1. 12 論文チェックリスト（公式 URL・照合対象・主張修正有無）

| # | 論文 | 公式 URL | 照合対象（本文／実験設定／評価指標） | 本研究の主張修正有無 ＆ 修正内容 |
|---|---|---|---|---|
| 1 | **Bhattamishra et al. (ICLR 2024 Oral)** | https://openreview.net/forum?id=ekeyCgeRfC / https://arxiv.org/html/2310.03016 | 離散ブール関数（パリティ・疎パリティ等）の ICL 実験設定（Transformers および比較対象系列モデル）・ガウス消去/NN 比較指標 | **修正あり（重大）**: パリティ／$\mathbb{F}_2$ 線形写像での ICL 困難性は対象実験条件における実証的限界（一般的証明ではない）であり、新規発見ではなく既知現象の表現対照拡張であると明記。 |
| 2 | **Fang et al. (2025, arXiv:2504.19395)** | https://arxiv.org/html/2504.19395v2 | 全単射換字暗号 vs 非全単射ノイズの対照設定・検索 vs 学習の分離指標 | **修正あり**: 全単射同士（`REP-1` vs `REP-3`）・一様合成課題・`Task B-seen/C` 分離との差分を明記。 |
| 3 | **Korrapati et al. (2025, arXiv:2508.10235)** | https://arxiv.org/html/2508.10235v1 | OpenWebText 単一換字暗号・スクラッチ訓練 Transformer 設定・復号精度 | **修正あり**: 自然言語統計・スクラッチ訓練と本研究の一様事前分布・凍結 LLM（3 ファミリー・5 チェックポイント・7 実行条件・88,960 推論レコード）・非 LLM 参照器比較の差分を明記。 |
| 4 | **Wu et al. (NAACL 2024)** | https://aclanthology.org/2024.naacl-long.47/ | 反事実 11 タスク設定・標準 vs 反事実精度差 | **継続反映**: 表面/反事実脆弱性は既知とし、情報量保存 $\mathrm{GL}(4,\mathbb{F}_2)$ 対照＋`CTRL-06G` 共通低下を差別化軸へ限定。 |
| 5 | **Mirzadeh et al. (ICLR 2025)** | https://arxiv.org/abs/2410.05229 | GSM-Symbolic テンプレート変種・精度分散指標 | **継続反映**: 表面変動脆弱性は既知とし、`Task A/B-seen/C` 完全分離設計を差別化軸として明記。 |
| 6 | **Motwani et al. (NeurIPS 2024)** | https://arxiv.org/abs/2402.07510 | Secret Collusion ステガノ設定・監視検知指標 | **継続反映**: 新規ステガノ提案ではなく無鍵不可能性（B1–B4）・非 LLM 対照境界面評価であることを再確認。 |
| 7 | **Lake & Baroni (ICML 2018, SCAN)** | https://proceedings.mlr.press/v80/lake18a.html | SCAN systematicity 分割・Seq2Seq 評価 | **継続反映**: 組合せ汎化失敗自体は既知とし、凍結 LLM ICL 上の表現・出力 2 軸部分的対照設計を差別化軸へ限定。 |
| 8 | **Keysers et al. (ICLR 2020, CFQ)** | https://openreview.net/forum?id=SygcCnNKwr | MCD 分割・意味解析 exact match | **継続反映**: 組合せ発散による低下は既知とし、有限体符号化＋`CTRL-06G` 比較を差別化軸へ限定。 |
| 9 | **Kim & Linzen (EMNLP 2020, COGS)** | https://aclanthology.org/2020.emnlp-main.731/ | COGS 構造汎化分割・exact match | **継続反映**: 構文汎化失敗は既知とし、出力形式差・量子化書式ドリフト分解を差別化軸へ限定。 |
| 10 | **Garg et al. (NeurIPS 2022)** | https://proceedings.neurips.cc/paper_files/paper/2022/hash/c529dba08a146ea8d6cf715ae8930cbe-Abstract-Conference.html | 連続関数族 ICL・最適線形推定器対照 | **継続反映**: 連続関数＋スクラッチ訓練との差分（離散 $\mathbb{F}_2^4$・凍結 LLM・非優越検証）を明記。 |
| 11 | **Akyürek et al. (ICLR 2023)** | https://openreview.net/forum?id=0g0X4H8yN4I | 線形回帰 ICL・GD/Ridge 実装解析 | **継続反映**: 内部機構理論解析ではなく安全境界面プロトコル実証であることを明記。 |
| 12 | **Wei et al. (EMNLP 2023)** | https://arxiv.org/abs/2305.08298 | Symbol Tuning（fine-tuning）・中立記号 ICL 精度 | **継続反映**: 推論専用凍結 LLM 下での表現・出力形式境界測定との差分を明記。 |

---

## 2. `GPU-G06` 審査確認項目
- [x] 超近接 3 論文（Bhattamishra 2024, arXiv:2504.19395, arXiv:2508.10235）の実験設計・所見・差分を `docs/RELATED_WORK.md` へ統合
- [x] 全 12 論文の一次精査対照マトリクス表および公式 URL を整備
- [x] 「既知の現象（再確認）」と「本研究固有の統合的貢献候補（3 点）」を厳格仕分け
- [x] 全付録・全関連分野の網羅的システマティックレビューではなく、独立監査による最終確認を前提とする誠実な限界節を明記
