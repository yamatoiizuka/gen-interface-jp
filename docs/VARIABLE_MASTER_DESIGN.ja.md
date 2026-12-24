# 設計: 和文は Noto の 2 マスター、欧文は Inter の 8 マスター

状態: 実装済み（2026-12-25）。当初の精度目標との差とリリース前の確認事項を下記に記録した。
[配信手順と検証結果](VARIABLE_DELIVERY.md)も参照。

## 決定事項

1. **可変版の和文は Noto Sans JP Variable の一番細い形と一番太い形の 2 つだけを持つ。**
   拡大・縮小・移動を一度に計算し、丸めは 1 回にする。これを「調整済み Noto 和文 Variable」と呼ぶ。
2. **静的版の太さは変えない。** 各ウェイトが使う Noto の wght(100 / 270 / 355 / 465 / 575 / 690 / 800 / 900)と、
   欧文の Inter の範囲(Thin = 125、ExtraBold = 775)は現行のまま。
3. **wght 軸のカーブは和文基準にする。** 名前付きの 8 ウェイトで、和文が静的版と同じ Noto の位置に来るようにする。
4. **欧文は Inter のマスターを 8 つ持ち、カーブの差を打ち消す。**
   Thin / ExtraLight / Light / Regular / Medium / SemiBold / Bold / ExtraBold。全名前付きウェイトを持つ。
5. **静的版の和文は各ウェイトで Noto から直接計算する。** 太さと送り幅は維持し、左余白の移動を輪郭に含める。
6. **欧文の元データは現行どおり。** 可変版は `InterVariable.ttf`、静的版は公式の静的 Inter(Thin / ExtraBold は `InterVariable.ttf` の 125 / 775)。
   Inter の UFO 再ビルドは行わない。

7. **点の省略は IUP 許容差0。** 和文に量子化や誤差予算を設けない。可変版の Display は Normal の整数平行移動とする。
8. **配信入力は Micro に統一。** サイトは `dist/variable/micro/webfont/` の CSS と WOFF2 を読み込む。
   Pages CI は `make preview` を先に実行し、生成物に対してテストする。

9. **既定は Thin（100）。** 2048 UPM で Thin の座標を保存し、丸め済みの Black との差を
   1本だけ記録する。Regular を独立に保存する場合の最大誤差0.5は約0.97になるが、
   全ウェイトで1単位以内を維持し、配信容量を削減できる。STAT では Regular を標準とする。
10. **上下の仮想点は両端から補間する。** 上は `yMax + tsb`、下はそこから縦送りを引く。
    静的版の縦原点は各ウェイトで直接計算する。横送りと HVAR・VVAR は8点を使う。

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
Noto Sans JP Variable (1000 UPM)
  └─ build_family（字幅・配置・輪郭・縦原点を共有）
       ├─ 静的版    各ウェイトで直接計算 + 静的 Inter（両端は InterVariable）
       └─ direct   可変版用の16条件 + InterVariable
            └─ 和文の両端と8点の送り幅 + 欧文の8点 → 2軸 → YAKU → Micro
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
静的版は Gen の avar を経由せず、各ウェイトの Noto wght を直接指定する。

## Inter のマスター

InterVariable を opsz 14 / 32 で各8点展開する。両端は125 / 775を使う。
7点版では Bold の複合グリフに最大2単位の差が出た。8点化の WOFF2 増分が
150 KB 以下だったため全点を採用した。比較用の旧生成経路は削除した。
direct 生成時に gvar、HVAR、VVAR、GPOS が使う GDEF の支持区間を和文のカーブにそろえる。

## Gen 静的

`make font` と `font.build` は単独で動く。`_noto_geometry_instance` が
Noto のインスタンスを浮動小数のまま保持し、`build_family` が加工前後の
lsb の差から横移動を求める。`_write_noto_geometry` は GID を検査し、
分割・改名を解決して輪郭と縦原点を作る。最後に `_install_final_ss09_features`
が整数移動で別字形を作る。この処理は可変版の direct と共通。

静的版では Display も `round(S × (U × x + s_g(Display)))` として各点を
1回だけ丸める。可変版では opsz と wght の交差項を避けるため、
Display の横移動を丸めて Normal に加える。中間ウェイトでは丸め済みの両端から補間する。

## リリース前に残る判断

- 第3〜5段の実測にある静的 Inter との差、旧版との表示位置の差を許容するか。
- macOS Chrome で軸端と中間、和欧混植、サブセット境界でのカーニングを目視確認する。
- 配布形態とバージョン番号を決める。今回のビルドでは公開も変更も行っていない。

## 第1〜5段の実測（2026-12-25）

### 調整済み和文と2軸版

direct の加工前後の lsb 差を使い、合成後の ss09 の移動は最終単位で加える。
Noto に同名のない91個は ss09 が89個、U+30FB の分割と uni2035.orig の改名が各1個。
元が不明なグリフは0個。uni2027.ss09 は Inter の複合字。和文16,621個のうち輪郭ありは16,594個。
IUP 許容差は0。Display は Normal の整数平行移動で、移動量の丸め誤差は最大0.45。
各点の x・y 絶対差の大きい方を集計し、Display の整数平行移動を除いた。
Normal と Display は全8ウェイトで同じ。新静的版との差は第5段に記す。旧版との HVAR・VVAR と gvar 仮想点の送り幅差も0。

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

### 第5段　静的版で変わるもの

0.8.1 に対し16書体の全グリフで横・縦送りが一致。欧文の輪郭とレイアウト表も不変。
`verify_static_rounding.py` は和文25,746,224点を検査し、丸め前の Noto から
最大0.5単位。非空の単純グリフは先頭点の OVERLAP_SIMPLE を保持する。
変更表は glyf、loca、hmtx、vmtx、head、書体によって hhea、vhea。
head.flags は1から3。左余白を輪郭に含め、空グリフの lsb を0にする。

旧版の x を `x − xMin + lsb` に直し、グリフごとに最大絶対差を集計した。
旧版の二段階の丸めと左余白の丸めが重なり、目標の2を超えるものがある。
縦原点は空グリフを含む。比較対象は静的版の検査で Noto 由来と判定した16,603個。

| 0.8.1 からの差 | 0 | 1 | 2 | 3 |
| --- | ---: | ---: | ---: | ---: |
| 表示位置 | 516 | 167,172 | 92,487 | 5,329 |
| 縦原点 | 146,650 | 115,794 | 3,204 | 0 |

### 可変版と静的版の比較

可変版の和文集合は空の制御用スロット18個を含む16,621個。
各グリフの輪郭をHarfBuzzの正規化位置で補間し、整数に丸めてから
全点の x・y の最大絶対差を求めた。各欄は差別の件数。縦原点は両サイズ共通。

| wght | Normal 輪郭 0 / 1 | Display 輪郭 0 / 1 | 縦原点 0 / 1 / 2 |
| ---: | ---: | ---: | ---: |
| 100 | 16621 / 0 | 306 / 16315 | 16621 / 0 / 0 |
| 200 | 298 / 16323 | 238 / 16383 | 16461 / 160 / 0 |
| 300 | 308 / 16313 | 241 / 16380 | 16311 / 310 / 0 |
| 400 | 294 / 16327 | 237 / 16384 | 16450 / 169 / 2 |
| 500 | 341 / 16280 | 241 / 16380 | 16494 / 125 / 2 |
| 600 | 300 / 16321 | 224 / 16397 | 16409 / 210 / 2 |
| 700 | 292 / 16329 | 239 / 16382 | 16441 / 180 / 0 |
| 800 | 16621 / 0 | 322 / 16299 | 16621 / 0 / 0 |

輪郭の両端は Normal で一致。Display は整数移動の丸め、中間は補間後の丸めも
加わり最大1単位。可変版の Noto に対する最大誤差は600の0.984600。
単純グリフの OVERLAP_SIMPLE は Noto・Inter の完全インスタンス化で
fontTools が既定で付けた印を継承する。

縦原点は本文用15,219個で全件一致。本文用以外は静的版が上余白を縮小せずに残すため、
原点が輪郭の最高点にも依存する。U+FB01 と U+FB03 は600から700の間で
最高点が入れ替わる。400〜600は静的版1729、両端を直線補間した可変版1727で、
差2は合計12件。両端の縦原点と全ウェイトの送り幅を合否に使い、中間の差は記録にとどめる。

2軸・YAKU・Micro の各版で、横・縦送りの差は和文265,936件すべて0。
縦原点の絶対差0 / 1 / 2は263,616 / 2,308 / 12件。
HarfBuzz の縦組みで和文16,141符号位置を vert、vert + vhal、vert + ss09 で照合。
置換先は全一致、y_offset の絶対差0 / 1 / 2は各版・各機能で257,654 / 590 / 12件。
差1は各サイズの100〜800順に0、35、33、46、34、106、41、0件。差2は縦原点と同じ。

可変版の欧文は direct と一致するが、0.8.1 とは横送りが34件異なる
（−1が33件、+1が1件）。Normal の500 / 700で17 / 11件、Display で2 / 4件。
公式静的 Inter と InterVariable のインスタンスの差で、908c207でも同じ。縦送りは全一致。

908c207 と各版の TTF で異なる表は head、vmtx、gvar のみ。
2軸版の gvar を展開すると上下の仮想点以外は全件一致。
縦原点の変更で Micro の WOFF2 は7,228バイト、サブセット合計は8,576バイト減った。

欧文の複合字には以前から `USE_MY_METRICS` により部品の縦原点が使われるものがある。
HarfBuzz が可変版で返す原点と静的版の表の `yMax + tsb` を比べると、両端で各1,218字が
異なる（16条件では各1,214〜1,279字）。欧文を縦組みで正立させる場合に限る。
静的版も HarfBuzz で組むと部品のメトリクスを使うため、この件数は描画差の件数とは異なる。

## 第6段の実測

空の `dist/` から `make preview` 完了まで263秒（依存導入を除く）。
Micro の配信は Google Fonts の順序と重複を保持する。日本語120、キリル・ベトナム語・
拡張ラテン・ラテン各1、残り8の合計132本で8,970,480バイト。既定 Regular の10,927,976から
1,957,496バイト減（−17.9%）。旧配信版8,259,760からは710,720バイト増（+8.6%）。
CSS は103,295バイト、gzip レベル9で30,675バイト。

| 版 | TTF | WOFF2 | gvar |
| --- | ---: | ---: | ---: |
| 2軸 | 13,496,984 | 5,682,244 | 7,169,976 |
| YAKU | 13,666,280 | 5,687,856 | 7,336,632 |
| Micro | 13,849,472 | 5,716,360 | 7,519,216 |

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
PYTHONPATH=src .venv/bin/python scripts/verify_static_rounding.py dist-baseline/ttf-0.8.1
```

`verify_static_rounding.py` は表示位置・縦原点・縦組みオフセットの分布と全16条件の合計を出す。

## 守ること

- リリースはドラフトまで。`gh release create` には `--draft`、`make npm-publish` は実行しない。
- `git push origin main` は人間の指示があるまで行わない。作業は `codex/variable-ufo-experiment` で進める。
- README などの jsDelivr の URL は `@latest` のまま。
- パイプラインを変えたら `docs/ARCHITECTURE.md` と `docs/ARCHITECTURE.ja.md` を両方更新する。

[Draft PR #40](https://github.com/yamatoiizuka/gen-interface-jp/pull/40)
