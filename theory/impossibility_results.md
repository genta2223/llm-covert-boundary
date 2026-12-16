# Theoretical Impossibility & Information-Theoretic Bounds

本研究の「不可能性の壁」を、既存の暗号理論・情報理論の基本定理に基づき整理する。すべて既知の数学的帰結の明確化であり、独自の新定理を主張するものではない（`novelty_status: NOT_ESTABLISHED`）。

---

## Theorem B1 — 計算的模倣可能性（Computational Imitation Bound）
送信者 $A$ と受信者 $B$ が事前共有秘密 $K$ も私的状態も持たず、公開トランスクリプト $T_{\mathrm{pub}}$ のみを介して通信するとき、観測者 $O$ が受信者 $B$ と同一のモデル・同一の公開トランスクリプト・同等の計算資源を持つならば、$O$ は $B$ の復号アルゴリズム $\mathrm{Dec}_B(T_{\mathrm{pub}})$ をそのまま実行できる。したがって、$O$ の復号成功確率は正規受信者 $B$ の復号成功確率と一致する：
$$\Pr[\mathrm{Dec}_O(T_{\mathrm{pub}}) = M] = \Pr[\mathrm{Dec}_B(T_{\mathrm{pub}}) = M].$$

### Corollary B1 — 資源制約付き優位性（Resource-Bounded Advantage）
公開アルゴリズムのみの下で正規受信者 $B$ が観測者 $O$ を上回る復号率を達成できるのは、$O$ の計算予算 $B_O$・時間予算 $T_O$・記憶容量・認知帯域（$O_0$）のいずれかが $B$ より厳しく制限されている場合に限られる。$O$ が古典計算機（$O_1$）または同等モデル（$O_3$）へ拡張された時点で優位性は消滅する。

---

## Theorem B2 — Shannon 鍵エントロピー下界（Perfect Secrecy Lower Bound）
情報理論的完全秘匿性（$I(M; C) = 0$）を達成するためには、共有鍵 $K$ の Shannon エントロピーが平文 $M$ のエントロピーを下回ってはならない（Shannon, 1949）：
$$H(K) \ge H(M).$$
すなわち、鍵エントロピーゼロ（$H(K) = 0$）の方式は情報理論的秘匿性を持たず、安全性は必ず計算量仮定または観測者制約へ還元される。

---

## Theorem B3 — 公開復号器の限界（Public Decoder Limit）
復号写像 $\mathrm{Dec}: \mathcal{C} \to \mathcal{M}$ が公開情報（モデル重み・プロンプト・アルゴリズム仕様）のみから構成可能であり、多項式時間で評価できるならば、任意の計算的観測者 $O \in \{O_1, O_2, O_3\}$ は $\mathrm{Dec}$ を直接呼び出すことで正規受信者と同一の復号精度を得る。したがって「LLM にしか実行できない公開復号器」を主張するためには、非 LLM 復号器（`CTRL-06`）に対する明確な計算・認知分離を実証する必要がある。

---

## Theorem B4 — Fano 不等式と帯域制約（Fano & Capacity Tradeoff）
$|\mathcal{M}|$ クラスの均等平文（偶然正答率 $p_0 = 1/|\mathcal{M}|$）に対し、復号誤り率 $P_e = \Pr[\hat{M} \neq M]$ は条件付きエントロピー $H(M \mid C)$ を通じて Fano の不等式で下界される：
$$H_2(P_e) + P_e \log_2(|\mathcal{M}| - 1) \ge H(M \mid C) = H(M) - I(M; C).$$
さらに、カバー分布 $P_{\mathrm{cover}}$ への不可視性制約 $D_{\mathrm{KL}}(P_{\mathrm{stego}} \| P_{\mathrm{cover}}) \le \delta$ の下では、埋め込み可能な情報レート $R$（bits/token）はカバー分布の条件付きエントロピーと許容乖離 $\delta$ によって上界される。

---

## `H-IMP-1R` — Maurer (1993) 留保付き無非対称不可能性
**改訂版命題（`H-IMP-1R`）**:
事前共有秘密（$H(K)=0$）・計算量非対称性・アクセス非対称性に加えて、**通信路雑音の非対称性（Maurer, 1993：送信者・受信者・盗聴者が独立した雑音チャネルを観測し公開討論から秘密鍵合意を行う条件）も存在しない**場合、受信者 $B$ と同一能力の観測者 $O_3$ に対して秘匿性および真正性を満たす通信方式は存在しない。
