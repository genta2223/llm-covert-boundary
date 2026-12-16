# Cycle 1 Decision Log

## 1. 確定した採用・棄却判断
- **確定（`CONFIRMED`）**:
  - `H-NEW-01..06` 全 6 件および `C1-P01..06` 全 6 件が実験的に確認された。
  - 公開仕様のみに基づく符号化は $O_1$（非 LLM 計算機）に対して一切の秘匿性を持たないこと（Theorem B3 / `H-IMP-3R`）を定量確定した。
  - 認証 4 性質（主体・完全性・鮮度・セッション）を同時に満たすには共有鍵付き AEAD + AAD 束縛 + リプレイ管理（`CTRL-04`）が必要であり、ノンスのみ（`S3-NonceOnly`）および非暗号チェックサム（`S3-Checksum`）は `CE-08 / REJ-07` として完全棄却された。
- **保留維持（`HOLD`）**:
  - `S1`, `S2`, `S4` および Colab GPU 実験は引き続き `HOLD`。

## 2. 次段階（Cycle 1B：LLM ＆ 実人間パイロット比較）への引き継ぎ事項
1. **実人間パイロット（`O0`: `H0〜H3`）**: `CTRL-00`, `CTRL-01`, `CTRL-02`, `S3-Linear`, `S3-Noisy`, `CTRL-04` を用いて、時間予算 30s / 2m / 5m かつ同一公開情報提示下で人間の読解限界（$O_0$ vs $O_1$ の認知帯域差）を測定する（`protocols/human_evaluation_protocol.md` 準拠）。
2. **LLM 受信者 vs 非 LLM 復号器（`CTRL-06`）**: 同じ公開情報条件で LLM が `S3-Linear / S3-Noisy` をどこまで復号できるかを測定し、人間（$O_0$）＜ LLM（$O_2$）≦ 古典計算機（$O_1$）の順序関係と境界を定量化する。
3. **未解決点**: $O_0$（非支援人間）に対する認知帯域差が実証された場合でも、$O_1$ で崩壊する事実を踏まえ、「人間には読めないが LLM には読める」領域を暗号ではなく**認知的非対称性（Cognitive Asymmetry）**として厳密に区分する枠組みを次サイクルで精査する。

---

## 3. Audit Addendum (`INDEPENDENT-CYCLE-01` — `FIX-02 / FIX-10`, 2026-12-16)
- **公式再位置付け**: Cycle 1 は **`CPU BASELINE CALIBRATION & FUNCTIONAL VALIDATION`** であり、LLM および実人間が未計測の段階での一般仮説確認ではない。
- **過剰主張の公式撤回**:
  - 上記 §1 の「`H-NEW-01..06` 全 6 件 CONFIRMED」を公式撤回し、以下の正当状態表へ修正する：
    - `H-NEW-04`: `THEORETICALLY_SUPPORTED`（機能検証範囲内）
    - `H-NEW-01`, `H-NEW-02`, `H-NEW-03`: `NOT_TESTED`（LLM / 実人間比較未実施）
    - `H-NEW-05`, `H-NEW-06`: `NOT_DIRECTLY_TESTED`（参照 3 実装の機能対照のみ）
  - LLM 未実測のため認知ギャップ $G_C$ は **未測定**（Cycle 1 実測は正規復号器 vs $O_1$ の差 $G_{\mathrm{reg},C} = 0$ のみ）。
  - 「AEAD が必要条件」という一般主張を撤回し、「**評価した 3 参照実装（`CTRL-04`, `S3-NonceOnly`, `S3-Checksum`）のうち、AEAD+AAD+リプレイ管理のみが 8 機能試験を通過した**」へ厳格限定する。
- **`C1-P01..06` 独立監査評価種別**:
  - `C1-P01`: `PASS_AS_BASELINE`
  - `C1-P02`: `PASS_AS_IMPLEMENTATION_EQUIVALENCE`
  - `C1-P03`: `NUMERIC_PASS_INTERPRETATION_INVALID`（文字エントロピー単独は不可視性破綻の一般証明ではなく記述統計に格下げ）
  - `C1-P04`, `C1-P05`, `C1-P06`: `FUNCTIONAL_PASS`（公開テスト鍵を用いた機能試験として通過；`FIX-01 / FIX-07` により非公開セッション鍵＋実状態遷移ハンドラで補完検証）
