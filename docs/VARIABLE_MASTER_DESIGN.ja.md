# 設計: 和文は Noto の 2 マスター、欧文は Inter の 8 マスター

状態: 実装済み（2026-12-24）。当初の精度目標との差とリリース前の確認事項を下記に記録した。
[配信手順と検証結果](VARIABLE_DELIVERY.md)も参照。

## 決定事項

1. **和文は Noto Sans JP Variable の一番細い形と一番太い形の 2 つだけを持つ。**
   拡大・縮小・移動を一度に計算し、丸めは 1 回にする。これを「調整済み Noto 和文 Variable」と呼び、和文の唯一のマスターにする。
2. **静的版の太さは変えない。** 各ウェイトが使う Noto の wght(100 / 270 / 355 / 465 / 575 / 690 / 800 / 900)と、
   欧文の Inter の範囲(Thin = 125、ExtraBold = 775)は現行のまま。
3. **wght 軸のカーブは和文基準にする。** 名前付きの 8 ウェイトで、和文が静的版と同じ Noto の位置に来るようにする。
4. **欧文は Inter のマスターを 8 つ持ち、カーブの差を打ち消す。**
   Thin / ExtraLight / Light / Regular / Medium / SemiBold / Bold / ExtraBold。全名前付きウェイトを持つ。
5. **静的版の和文は調整済みマスターから書き出す。** 太さと送り幅は維持し、左余白の移動を輪郭に含める。
6. **欧文の元データは現行どおり。** 可変版は `InterVariable.ttf`、静的版は公式の静的 Inter(Thin / ExtraBold は `InterVariable.ttf` の 125 / 775)。
   Inter の UFO 再ビルドは行わない。

7. **点の省略は IUP 許容差0。** 和文に量子化や誤差予算を設けない。Display は Normal の整数平行移動とする。
8. **配信入力は Micro に統一。** サイトは `dist/variable/micro/webfont/` の CSS と WOFF2 を読み込む。
   Pages CI は `make preview` を先に実行し、生成物に対してテストする。

9. **既定は Thin（100）。** 2048 UPM で Thin の座標を保存し、丸め済みの Black との差を
   1本だけ記録する。Regular を独立に保存する場合の最大誤差0.5は約0.97になるが、
   全ウェイトで1単位以内を維持し、配信容量を削減できる。STAT では Regular を標準とする。
10. **上下の仮想点は両端から補間する。** 上は `yMax + tsb`、下はそこから縦送りを引く。
    静的版も同じマスターから書き出す。横送りと HVAR・VVAR は8点を使う。

## なぜこの形か

- Noto も Inter も中間ウェイトの形は持っていない。Noto は Thin と Black の 2 点、Inter は Thin / Regular / Black の 3 点で、
  中間は補間し、太り方は各フォント固有のカーブ(avar)で決めている。
- Gen 可変は wght 軸が 1 本なのでカーブも 1 本しか持てない。2 つのカーブは少し違うため、どちらかを基準にするともう片方が中間でずれる。
- 和文は 1 万 6 千グリフあり、欧文は約 2,900 グリフ。補正のデータは欧文側に置くほうがずっと小さい。
  したがって和文を直線のまま保ち、カーブを和文に合わせ、欧文にマスターを足す。
- 旧可変版(Inter 基準のカーブ、和文 2 本)は、和文が Medium で最大 11 単位、SemiBold で最大 9 単位、静的版より細い。

## 旧版の問題(実測)

| 項目 | 値 |
| --- | --- |
| 静的版の和文の丸め | 2 回(2048 UPM への変換時と、合成時の 0.925 倍)。Noto から最大 1.0 単位 |
| 2048 UPM の中間ファイルと Noto の正確な値 | 最大 0.5 単位 |
| 旧可変版 Regular と静的 Regular(Regular マスター導入後) | 中央値 4、最大 5 単位 |
| 同、導入前 | 中央値 4、最大 8 単位 |
| 旧可変版、中間ウェイト | Bold で最大約 11、SemiBold で最大約 12 単位 |

静的版の最終座標は `round(0.925 × 中間ファイルの座標 + 51)` と 100% 一致する(縦方向、漢字 1,500 字で確認)。

## 構成

```
Noto Sans JP Variable (Thin / Black, 1000 UPM)
        │  拡大・縮小・移動・グリフ整理を 1 回の丸めで
        ▼
調整済み Noto 和文 Variable(2 マスター)   ← 和文の唯一のマスター
        ├──────────────► Gen 可変 = これ + Inter の 8 マスター(InterVariable.ttf から書き出し)
        │                 wght のカーブは和文基準
        └─ 各ウェイトで書き出し ─► Gen 静的 = これ + 公式の静的 Inter
```

## 調整済み Noto 和文 Variable

### 輪郭

Noto の座標 `(x, y)`(1000 UPM、小数のまま)に対して次を一度に計算し、最後に 1 回だけ丸める。

```
x' (Normal) = round(S × (U × x + s_g(Normal)))
x' (Display) = x' (Normal) + round(S × (s_g(Display) − s_g(Normal)))
y' = round(S × U × y + B)
U = 2.048   S = 0.925 (build.SCALE)   B = 51 (BASELINE_OFFSET を 2048 換算した値)
s_g = グリフごとの横移動。2048 UPM の整数で、現行の palt・トラッキング・glyphSpacing が決める
```

- Thin と Black の両方に適用し、デルタは「変換後の Black − 変換後の Thin」にする。
- `s_g` はウェイトによらない定数であることを確認済み(静的版 8 ウェイトで 東・国・あ・の・、・鬱 の輪郭の横位置が一致)。
  横移動を入れても直線関係は崩れない。
- 送り幅(hmtx / vmtx)は現行の計算結果をそのまま使い、リリース済みの静的版と完全一致させる。縦原点は輪郭と同じ2点補間に従う。
- `s_g`、送り幅、cmap 分割(U+30FB)、削除グリフ(〱〲 など)、ss09 / halt / vhal は、現行の加工(`build_family` の Step 2 と Step 4)の
  判断をそのまま使う。輪郭だけを Noto から計算し直す。
- Normal と Display は輪郭が同じで、トラッキングだけが違う。輪郭は 1 組にし、差は現行どおり opsz 軸で持つ。

## wght 軸のカーブ

HarfBuzz で fvar 単体を読んだ正規化値を avar 入力に、Noto 自身の avar 適用後の値を
出力に使う。下表は F2Dot14 の整数値（分母16,384）。負側に仕様上の −1 → −1 も置く。

| Gen | Noto | 入力 | 出力・Interの頂点 |
| ---: | ---: | ---: | ---: |
| 100 | 100 | 0 | 0 |
| 200 | 270 | 2341 | 2228 |
| 300 | 355 | 4681 | 5358 |
| 400 | 465 | 7022 | 8200 |
| 500 | 575 | 9362 | 10527 |
| 600 | 690 | 11703 | 12600 |
| 700 | 800 | 14044 | 14582 |
| 800 | 900 | 16384 | 16384 |

700 は (700 − 100) / 700 を直接丸めると14043になるが、HarfBuzz では avar がない段階で
14044になる。試作では入力14043に対して出力14582を定義したため、実際には14583に
補間された。正式版では全8点で avar の出力と HarfBuzz の正規化結果が一致する。
静的版の補間にも同じ出力を使う。

## Inter のマスター

InterVariable を opsz 14 / 32 で各8点展開する。両端は125 / 775を使う。
7点版では Bold の複合グリフに最大2単位の差が出た。8点化の WOFF2 増分が
150 KB 以下だったため全点を採用した。比較用の旧生成経路は削除した。
direct 生成時に gvar、HVAR、VVAR、GPOS が使う GDEF の支持区間を和文のカーブにそろえる。

## Gen 静的

1. 調整済みマスターを各ウェイトの Noto の位置で書き出す(丸め 1 回)。
2. 公式の静的 Inter と合成する。合成時の `scale` は 1.0、`baselineOffset` は 0 にする(調整はマスター側で済んでいる)。
3. Step 4 のパッチ(ss09、halt、vhal、vmtx)は現行どおり。

太さと送り幅は変わらない。和文の表示位置が最大3単位動くので、リリース時はバージョンを上げる。

## リリース前に残る判断

- 第3〜5段の実測にある静的 Inter との差、旧版との表示位置の差を許容するか。
- macOS Chrome で軸端と中間、和欧混植、サブセット境界でのカーニングを目視確認する。
- 配布形態とバージョン番号を決める。今回のビルドでは公開も変更も行っていない。

## 第1〜5段の実測（2026-12-24）

### 調整済み和文と2軸版

direct の加工前後の lsb 差を使い、合成後の ss09 の移動は最終単位で加える。
Noto に同名のない91個は ss09 が89個、U+30FB の分割と uni2035.orig の改名が各1個。
元が不明なグリフは0個。uni2027.ss09 は Inter の複合字。和文16,621個のうち輪郭ありは16,594個。
IUP 許容差は0。Display は Normal の整数平行移動で、移動量の丸め誤差は最大0.45。
各点の x・y 絶対差の大きい方を集計し、Display の整数平行移動を除いた。
Normal と Display は全8ウェイトで同じ。補間後の座標を整数化して新静的版と照合すると
全16条件で全点一致。旧版との HVAR・VVAR と gvar 仮想点の送り幅差も0。

| wght | 最大 | 中央値 | P95 |
| ---: | ---: | ---: | ---: |
| 100 | 0.500000 | 0.355600 | 0.488000 |
| 200 | 0.971988 | 0.429100 | 0.786300 |
| 300 | 0.945088 | 0.404944 | 0.741975 |
| 400 | 0.966475 | 0.435850 | 0.808325 |
| 500 | 0.971834 | 0.398994 | 0.738050 |
| 600 | 0.984600 | 0.412825 | 0.756575 |
| 700 | 0.959744 | 0.437900 | 0.798563 |
| 800 | 0.500000 | 0.352000 | 0.486800 |

欧文は16条件で direct と比較。非空2,915字の全点、2,937字の横送り、
英大小文字2,704組のカーニング調整の最大差は0。公式静的 Inter との比較では
輪郭構造自体が変わるため、この値は direct に対する一致を示す。

### 第4段

YAKU 50 の「？」は最も幅の広い ExtraBold の外接矩形を基準に中央に置く。
Thin 基準だと ExtraBold が右へ6単位はみ出すため。横の仮想点だけを動かす。

halt 適用後の「。」は YAKU 50 / 83 / 100、全ウェイトで opsz 8 / 14 / 32 ごとに
1,073 / 1,033 / 947。旧 Micro と全19,558個×72条件で照合。和文の送り幅と全字の
Micro 追加量（8 − 14）は一致。Inter は旧 HVAR の補間と新しい direct の丸め済み幅の差が
延べ16,068件（±1）。下表は各 YAKU 値で共通の不一致グリフ数。

| opsz | 100 | 200 | 300 | 400 | 500 | 600 | 700 | 800 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 8、14 各 | 0 | 217 | 0 | 0 | 143 | 343 | 439 | 0 |
| 32 | 563 | 352 | 165 | 0 | 188 | 491 | 694 | 619 |

### 第5段

direct の合成前データをレイアウトに使い、調整済みマスターの gvar から
輪郭・横送り・縦送り・縦原点を展開。合成は scale 1、baselineOffset 0。公式静的 Inter と既存のパッチを使う。
旧版16本と横・縦送り幅、欧文全点、GSUB / GPOS / GDEF / BASE / cmap / name が一致。
差のある表は16本の和集合で glyf、loca、head、hhea、hmtx、vhea、vmtx。
head.flags は1→3、Normal の head.xMax は+27〜29。hhea の左右余白や最大範囲も
輪郭に連動する。空グリフで lsb が28→0になるものがある。OS/2 は不変。
vmtx の上余白は最終輪郭と縦原点から再計算し、vhea の最小上下余白は最大±1変化。

#### 静的版で変わるもの

0.8.1 と比較したグリフごとの絶対差。表示位置は旧 x − xMin + lsb と新 x を比べ、
y 差も含めた全点の最大値を使う。輪郭のない字は表示位置の分布から除いた。
縦原点は空グリフを含めて yMax + tsb で比較した。両端の縦原点は全字一致。
旧版の二重丸め・左余白の丸めと、新版の端点補間で表示位置差が最大3になり、
従来の目標2以内には未達。追加補正は行わない。

| 対象 | 差0 | 差1 | 差2 | 差3 |
| --- | ---: | ---: | ---: | ---: |
| 表示位置 Normal | 188 | 71,884 | 53,828 | 6,852 |
| 表示位置 Display | 182 | 85,810 | 45,699 | 1,061 |
| 表示位置 合計 | 370 | 157,694 | 99,527 | 7,913 |
| 縦原点 Normal | 76,058 | 53,586 | 3,321 | 3 |
| 縦原点 Display | 76,058 | 53,586 | 3,321 | 3 |
| 縦原点 合計 | 152,116 | 107,172 | 6,642 | 6 |

### 縦組みの注意点

可変版と新静的版の縦原点は和文16,621字 × 16条件で全件一致。HarfBuzz の縦組みは
和文16,141符号位置を対象に vert、vert + vhal、vert + ss09 の各条件で
置換先と y_offset を照合し、2軸・YAKU・Micro とも差0。

欧文の複合字には以前から `USE_MY_METRICS` により部品の縦原点が使われるものがある。
HarfBuzz が可変版で返す原点と静的版の表の `yMax + tsb` を比べると、両端で各1,218字が
異なる（16条件では各1,214〜1,279字）。欧文を縦組みで正立させる場合に限る。
静的版も HarfBuzz で組むと部品のメトリクスを使うため、この件数は描画差の件数とは異なる。

## 第6段の実測

空の `dist/` から `make preview` 完了まで376秒（依存導入を除く）。
Micro の配信は Google Fonts の順序と重複を保持する。日本語120、キリル・ベトナム語・
拡張ラテン・ラテン各1、残り8の合計132本で8,979,476バイト。既定 Regular の10,927,976から
1,948,500バイト減（−17.8%）。旧配信版8,259,760からは719,716バイト増（+8.7%）。
CSS は103,295バイト、gzip レベル9で30,675バイト。

| 版 | TTF | WOFF2 | gvar |
| --- | ---: | ---: | ---: |
| 2軸 | 13,510,220 | 5,690,836 | 7,183,266 |
| YAKU | 13,679,516 | 5,694,756 | 7,349,922 |
| Micro | 13,862,708 | 5,723,648 | 7,532,506 |

和文 wght タプルは33,098から16,710、輪郭明示点は2,704,784から1,356,168に減った。
横送りだけのタプルもある。和文の opsz × wght は仮想点のみ148タプルで輪郭明示点は0。

Vite は CSS と全132本を `site/dist/variable/` にコピーする。

各文字で最後に一致する CSS 規則を使い、全8ウェイト × opsz 8 / 14 / 32 を照合した。
HarfBuzz で18,916文字の送り幅・外接矩形、472文字の縦組み位置、ラテン2,704組の
カーニング差は0。異体字セレクタの対応13,416件を保持する。
wght 50 / 900 は両方の字種で100 / 800に固定。halt の結果は第4段の表と同じ。

### CoreText と既定の名前

PostScript 名は `GenInterfaceJPVariable-Thin`。静的 Thin と区別でき、既定インスタンスと
ID 17 の Thin に合わせられる。ID 16 は Gen Interface JP Variable、STAT の flags 2 は400。
2軸と Micro で CoreText が返す順序は Thin / ExtraLight / Light / Regular / Medium /
SemiBold / Bold / ExtraBold、続いて同じ順の Display 8種。
ファイルを軸指定なしで開いた輪郭は100、Regular の CTFontDescriptor では400を明示した
輪郭と12字すべてで一致した。14 pt では opsz 14、2048 pt では自動で32。
CoreText は name ID 4 に各インスタンスの名前を足してフルネームを作るため、全インスタンスに
Thin が挟まる（Gen Interface JP Variable Thin Bold、PostScript 名は
GenInterfaceJPVariable-Thin_Bold）。既定と Regular はどちらも末尾が Thin Regular になる。
Noto Sans JP Variable も同じ名前の付け方で同じ結果になるので、そのままにしている。
ID 25 に PostScript 名の接頭辞 GenInterfaceJPVariable を入れた。
軸を読まないネイティブアプリやフォントの見本は Thin で表示される。Web 配信は CSS の
font-weight で決まるので影響しない。
FreeType 2.13.3 では700で外接矩形が1単位ずれる字がある（送り幅は一致）。

HarfBuzz と CoreText の最大差（輪郭座標 / 送り、フォント単位）は
50・100・800・900で0 / 0、200・300・500・600で0.0078125 / 0、
250で0.0078125 / 0.5、400で0.03125 / 0.017946未満、700で0.03125 / 0.020687未満。
詳細は [配信検証](VARIABLE_DELIVERY.md)。ブラウザ描画は対象外。

## 再現手順

リポジトリ直下で実行する。初回の旧版比較には、既存の `dist/` を事前に
`dist-baseline/` として退避しておく。旧版を持たない場合でもビルドは可能。

```sh
uv sync --frozen --extra dev
npm ci --prefix site
npm run lint --prefix site
make preview
export PYTHONPATH=src
.venv/bin/python scripts/verify_vertical.py
.venv/bin/python scripts/verify_inter_masters.py
.venv/bin/python scripts/verify_subsets.py
.venv/bin/python scripts/verify_coretext.py          # macOS、Swift
.venv/bin/python scripts/verify_coretext.py --micro
.venv/bin/python -m pytest -q
```

旧版比較には `dist-baseline/ttf-0.8.1/` と
`dist-baseline/variable/delivery/inter-2048/micro/` を使う。

```sh
PYTHONPATH=src .venv/bin/python scripts/verify_noto_master.py
PYTHONPATH=src .venv/bin/python scripts/verify_noto_master.py dist/variable/two-axis/GenInterfaceJP-VF.ttf
PYTHONPATH=src .venv/bin/python scripts/verify_tracking.py
PYTHONPATH=src .venv/bin/python scripts/verify_static_master.py
```

`verify_static_master.py` の各行末に縦原点と表示位置の絶対差の分布、末尾2行に全16条件の合計を出す。

## 守ること

- リリースはドラフトまで。`gh release create` には `--draft`、`make npm-publish` は実行しない。
- `git push origin main` は人間の指示があるまで行わない。作業は `codex/variable-ufo-experiment` で進める。
- README などの jsDelivr の URL は `@latest` のまま。
- パイプラインを変えたら `docs/ARCHITECTURE.md` と `docs/ARCHITECTURE.ja.md` を両方更新する。

[Draft PR #40](https://github.com/yamatoiizuka/gen-interface-jp/pull/40)
