# これまでに試したこと

過去の報告30本を1本にまとめたものです。現在の仕様は [current/](../current/README.md) にあります。
元の報告、測定結果、使い捨てスクリプトはGitタグ `evidence-archive-2026-12-29` に残っています。

```bash
git show evidence-archive-2026-12-29:python/docs/history/CAUSAL_ROOF_GATE.md
git checkout evidence-archive-2026-12-29 -- python/docs/evidence/results/line-kernel
```

表の数字は、それぞれの当時の実装を測ったものです。現在の対応率ではありません。

## 結論

- 屋根は外周全体から1つの連続した面として作る。矩形ごとに屋根を完成させてからつなぐ方式には戻らない。
- 矩形分割は、どの端を妻にするかを選ぶ手がかりとしてだけ使う。
- 平面性やメッシュ検証に通ることは、屋根として自然であることの証明にならない。
- 解けない形は理由を付けて断る。別の方式へ黙って切り替えない。

## 経緯

| 段階 | 試したこと | 結果 | 判断 | 元の報告 |
| --- | --- | --- | --- | --- |
| 矩形の最小分割 | 直交形を最少個数の矩形に分ける | 個数の最小性は証明つきで実装 | 採用。ただし分割線は屋根の線ではない | `MINIMUM_PARTITION_PLAN`、`RECTANGULAR_PARTITION_EVALUATION` |
| 矩形ごとの屋根を接続 | 矩形ごとに屋根を作り、L・T・十字などの接続規則でつなぐ | ずれた接触、平行な接触、部分的な接触に一般規則がなく、接続の種類が増え続けた | 不採用 | `CANONICAL_MIGRATION`、`CANONICAL_EVALUATION`、`RELATION_TOPOLOGY_SUPPORT`、`ORTHOGONAL_BLOCKERS`、`OPPOSITE_ATTACHMENTS`、`COVERAGE`、`END_TO_END_EVALUATION` |
| 建物の部位として解釈 | 矩形を主棟・枝棟にまとめ、端の形を先に決める | 端の決定は整理できたが、「別々の建物がくっついて見える」問題は残った | 端を先に決める考え方だけ採用 | `ROOF_PART_INTERPRETATION_EVALUATION`、`ARCHITECTURAL_AUTHORITY_AUDIT`、`ARCHITECTURAL_AUTHORITY_RESULT`、`ROOF_END_CONSTRAINTS`、`EAVE_FREE_FACE`、`USER_FACTORY_ROOF_EVIDENCE` |
| 大きな矩形領域を探す | 最小分割にこだわらず、重なりのない矩形の組を広く探す | スクリーンショット4例のうち2例は、どの組でも作れなかった | 不足は探索ではなくモデル側と判明 | `ROOF_REGION_CONTRACT`、`ROOF_REGION_COMPOSITION`、`RECEIVER_GENERATION`、`REGION_MODEL_DOMAIN`、`RECURSIVE_REGIONS` |
| 論文の集約手順を再現 | Laycock/Dayの領域集約を13例で再現 | 所有の優先順位が論文に書かれておらず、結果が一つに決まらない | 自動判断の根拠にしない | `LAYCOCK_REGION_DIAGNOSTIC` |
| 原因の切り分け | 小さな100例で、矩形の組と棟の向きを全部試す | 作れたのは6例だけ | 矩形の接続規則を増やすのをやめる | `CAUSAL_ROOF_GATE` |
| 外周全体の屋根（1.4.0） | 外周全体のスケルトンから面を作り、三角の端を妻に置き換える | 不均一な直交形145/150、代表的な建物形100/103、グリッド673/1000 | 採用 | `POLYGON_ROOF_RELEASE`、`ARCHITECTURE_62809e7` |
| 斜めの外周（1.5.0） | 任意角度の寄棟と、向かい合う軒が平行な端の切妻 | 斜めを含む建物形は切妻・寄棟とも43/43、一般の単純多角形は寄棟のみ40/40 | 採用 | `NON_ORTHOGONAL`、`ARBITRARY_ANGLE_EVALUATION` |
| 座標計算の線形化 | 面の式が決まっている場合は最適化せず直接解く | Grid20が約9.7秒から約0.1秒 | 採用 | `PLANE_EMBEDDING_EVALUATION` |
| 厳密カーネル | 辺の役割を最初から与え、誤差のない演算で面を作る | 固定入力1,384件すべてで成功。斜めの形は1棟に数秒以上かかることがある | 実行時には使わず、テストの答え合わせに使う | `KERNEL_CONVEX_PROOF`、`LINE_KERNEL_EVALUATION`、`LINE_KERNEL_PROOFS` |

## 2026-12-29の置き換え

1.5.0まで使っていた外部由来のスケルトン計算は、グリッドを削った形で止まることがあった
（同じ200形状で成功167）。これを `core/wavefront.py` に置き換えた。

- 採用: 全部の辺を同時に内側へ動かし、通った跡を屋根面にする。妻の辺は動かさない。
  同じ200形状すべてで切妻・寄棟とも成功し、厳密カーネルと一致する。
- 不採用: へこんだ角で重なり合う凸形に分け、低い面・高い面を選ぶ方式。直角の形では正しいが、
  斜めの建物の1.5〜12%で、軒につながらない浮いた面が出た。

## 未解決

- 厳密カーネルとの一致は有限個の形での確認であり、すべての形についての証明ではない。
- 建物の内側に垂直な壁が要る屋根は対応外として断る。
- 辺の途中で軒と妻が切り替わる形、穴のある外周、曲線の外周には対応していない。
