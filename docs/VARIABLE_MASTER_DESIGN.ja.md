# 設計: 和文は Noto の 2 マスター、欧文は Inter の 8 マスター

状態: 第1〜5段を実装。未達項目は実測欄を参照。2026-12-24 時点の `codex/variable-ufo-experiment`(コミット `366a048` まで)を前提にしている。
この文書だけで実装を始められるように、決定事項・根拠の数値・再現手順・未決事項をまとめる。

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

取りやめるもの: 4 / 6 単位グリッド(`variable_inter.quantize`)、誤差の大きいグリフへの Regular マスター(`variable_inter.regular_masters`、コミット `241a9b3`)、
和文の誤差予算による圧縮(`variable_compact` / `variable_delivery` の和文部分)。

## なぜこの形か

- Noto も Inter も中間ウェイトの形は持っていない。Noto は Thin と Black の 2 点、Inter は Thin / Regular / Black の 3 点で、
  中間は補間し、太り方は各フォント固有のカーブ(avar)で決めている。
- Gen 可変は wght 軸が 1 本なのでカーブも 1 本しか持てない。2 つのカーブは少し違うため、どちらかを基準にするともう片方が中間でずれる。
- 和文は 1 万 6 千グリフあり、欧文は約 2,900 グリフ。補正のデータは欧文側に置くほうがずっと小さい。
  したがって和文を直線のまま保ち、カーブを和文に合わせ、欧文にマスターを足す。
- 現行の可変版(Inter 基準のカーブ、和文 2 本)は、和文が Medium で最大 11 単位、SemiBold で最大 9 単位、静的版より細い。

## 現行の問題(実測)

| 項目 | 値 |
| --- | --- |
| 静的版の和文の丸め | 2 回(2048 UPM への変換時と、合成時の 0.925 倍)。Noto から最大 1.0 単位 |
| 2048 UPM の中間ファイルと Noto の正確な値 | 最大 0.5 単位 |
| 現行の可変版 Regular と静的 Regular(Regular マスター導入後) | 中央値 4、最大 5 単位 |
| 同、導入前 | 中央値 4、最大 8 単位 |
| 現行の可変版、中間ウェイト | Bold で最大約 11、SemiBold で最大約 12 単位 |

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
- 送り幅(hmtx / vmtx)は現行の計算結果をそのまま使い、リリース済みの静的版と完全一致させる。変わるのは輪郭の座標だけ。
- `s_g`、送り幅、cmap 分割(U+30FB)、削除グリフ(〱〲 など)、ss09 / halt / vhal は、現行の加工(`build_family` の Step 2 と Step 4)の
  判断をそのまま使う。輪郭だけを Noto から計算し直す。
- Normal と Display は輪郭が同じで、トラッキングだけが違う。輪郭は 1 組にし、差は現行どおり opsz 軸で持つ。

### 試作での結果

旧 `scripts/prototype_noto_master.py`（本実装に置換済み）では、現行の 2 軸 VF の和文グリフをこの方式で置き換えた。
`s_g` と縦の移動量は両端の静的マスターからの当てはめで求めている(本実装では加工の結果から直接取る)。

| 項目 | 値 |
| --- | --- |
| 対象 | 和文 16,243 グリフ(91 グリフは Noto に同名のグリフが無く対象外) |
| 字形の差(対 Noto、和文本来の軸位置) | 全ウェイトで中央値 0.5〜0.9、最大 1.2 単位 |
| 静的マスターとの差(同) | 中央値 1〜2、最大 3〜4 単位。静的版側の 2 回丸めを含む |
| 2 軸の WOFF2(点の省略は誤差 0) | 7,211,692 バイト(TTF 14,803,416) |
| 同(誤差 1 単位まで省略) | 7,090,172 バイト(TTF 14,507,560) |
| 比較: 現行の 2 軸(Regular マスターあり) | 5,984,796 バイト(TTF 12,697,952) |

以前「グリフ全体が最大 2.5 単位左右にずれる」と報告したのは、比較の位置合わせに hmtx の左余白の値を使ったためで、輪郭のずれではない。

## wght 軸のカーブ

Gen の各ウェイトについて、和文の位置を次で定める。`t(w)` は Noto の wght を Thin = 0、Black = 1 に正規化した値(Noto 自身の avar を通す)。

```
n(w) = (t(w) − t(465)) / t(465)        w < 400
n(w) = (t(w) − t(465)) / (1 − t(465))  w > 400
```

| Gen | Noto wght | t | n(和文基準) | Inter 自身が要る位置 |
| --- | --- | --- | --- | --- |
| 100 | 100 | 0 | −1 | −0.9167 |
| 200 | 270 | 0.1360 | −0.7283 | −0.6667 |
| 300 | 355 | 0.3270 | −0.3466 | −0.3333 |
| 400 | 465 | 0.5005 | 0 | 0 |
| 500 | 575 | 0.6425 | 0.2843 | 0.1800 |
| 600 | 690 | 0.7690 | 0.5376 | 0.3600 |
| 700 | 800 | 0.8900 | 0.7798 | 0.5400 |
| 800 | 900 | 1 | 1 | 0.7050 |

avar はこの 8 点を節点にする。和文は既定が Regular で、Thin 側と ExtraBold 側の 2 本のデルタ(同一直線上)を持つ。
右端の列は Inter 自身の正規化位置(Inter の avar を通した値、125〜775 で使う)。

## Inter のマスター

カーブを和文基準にしたとき、Inter を Thin / Regular / ExtraBold の 3 つだけで持つと中間でずれる。
`scripts/estimate_inter_masters.py` の見積もり(2048 UPM、変形量が上位 5% のグリフでの値):

| Inter に持たせる形 | 個数 | ExtraLight | Light | Medium | SemiBold | Bold |
| --- | --- | --- | --- | --- | --- | --- |
| Thin / Regular / ExtraBold | 3 | 0.3 | 4.4 | 7.5 | 7.0 | 3.6 |
| + Medium | 4 | 0.3 | 4.4 | 0 | 2.1 | 1.3 |
| + Light | 5 | 2.1 | 0 | 0 | 2.1 | 1.3 |
| + ExtraLight, SemiBold | 7 | 0 | 0 | 0 | 0 | 0.2 |
| 全ウェイト(採用) | 8 | 0 | 0 | 0 | 0 | 0 |

- 当初は7点を想定。実測で8点の増分が150 KB以下だったため8点を採用。
- これはカーブの差に Inter の変形量を掛けた計算値で、フォントを作って測ったものではない。典型的なグリフではこの半分ほど。
- 各マスターは `InterVariable.ttf` を `inter_weight(w)`(125〜775)と opsz 14 / 32 で書き出して作る。
- 輪郭と同じ補正を、送り幅(HVAR)とカーニング(GPOS / GDEF)にも入れる。
- `font.variable_direct` の8ウェイト×2光学サイズを使い、`grid_model(tags, weights)` で支持区間を作る。

## Gen 静的

1. 調整済みマスターを各ウェイトの Noto の位置で書き出す(丸め 1 回)。
2. 公式の静的 Inter と合成する。合成時の `scale` は 1.0、`baselineOffset` は 0 にする(調整はマスター側で済んでいる)。
3. Step 4 のパッチ(ss09、halt、vhal、vmtx)は現行どおり。

太さと送り幅は変わらない。和文の表示位置が最大3単位動くので、リリース時はバージョンを上げる。

## 実装の順序

各段で「完了の条件」を満たしてから次へ進む。

1. **`font/noto_master.py`(新規)**: 調整済みマスターを生成する。
   完了: 両端が Noto の正確な値から 0.5 単位以内(全グリフ)。送り幅が現行の静的版と全グリフ一致。
2. **可変版の和文を差し替える**: `variable_inter` の入力を調整済みマスターに変え、`quantize` と `regular_masters` を削除する。
   完了: 和文が 8 ウェイトで Noto の値から 1.5 単位以内(字形のみ、和文基準のカーブで)。
3. **カーブを和文基準にし、Inter を 8 マスターにする**。
   完了: 欧文が 8 ウェイトで静的 Inter から 1 単位以内(Bold を含む)。サイズと誤差を実測して記録する。
   7点とのサイズ・誤差を比較する。
4. **YAKU と Micro の段を通す**: 変更は不要のはずだが、halt の YAKU 追従と軸端のテストが通ることを確かめる。
5. **静的版を調整済みマスターから書き出す**(`font/build.py`)。
   完了: 新旧の静的版で送り幅が一致、和文の輪郭差が 2 単位以内、欧文は不変。
6. **サブセットとサイトを再ビルドし、ドキュメントを更新する**(`docs/ARCHITECTURE.md` と `.ja.md` は必ず両方)。

## 検証

- `.venv/bin/python -m pytest -q` で全量実行。成果物のないテストは skip される。
- 新版は輪郭の生の座標で比較し、旧静的版だけは表示位置 `x − xMin + lsb` に換算する。
- HarfBuzz と CoreText の両方で、100 / 250 / 400 / 600 / 800 の輪郭と送り幅が一致すること。
- 範囲外の wght(50、900)で和欧文がそろって端に固定されること。
- halt 適用後の約物の送りが YAKU 50 / 83 / 100 で一致すること。
- macOS Chrome での表示確認。軸端の変更(コミット `d035043`)以降、ブラウザでの確認は行っていない。

## 残る確認事項

- 新しい Micro 版のサブセット合計は第6段で測る。旧版は8,259,760バイト。
- CI で成果物を参照するテストの実行方法。

## 第1〜5段の実測（2026-12-24）

### 調整済み和文と2軸版

direct の加工前後の lsb 差を使い、合成後の ss09 の移動は最終単位で加える。
Noto に同名のない91個は ss09 が89個、U+30FB の分割と uni2035.orig の改名が各1個。
元が不明なグリフは0個。uni2027.ss09 は Inter の複合字。和文16,621個のうち輪郭ありは16,593個。
IUP 許容差は0。Display は Normal の整数平行移動で、移動量の丸め誤差は最大0.45。
全点の字形誤差は移動量を除いて測定。両端0.5、全ウェイト最大0.9898。
HVAR・VVAR と gvar 仮想点で旧静的版との送り幅差は全16条件で0。

| 構成 | TTF バイト | WOFF2 バイト |
| --- | ---: | ---: |
| 旧 delivery/inter-2048 | 12,697,964 | 5,985,640 |
| 修正前7点 | 20,991,556 | 9,003,156 |
| 整数移動7点 | 16,101,408 | 7,512,000 |
| 整数移動8点（採用） | 16,330,852 | 7,588,820 |
| YAKU | 16,500,212 | 7,595,124 |
| Micro | 16,683,468 | 7,625,260 |

8点化は WOFF2 +76,820 バイト。欧文2,915字の direct 全点差は7点版の Bold で最大2
（Normal 135字、Display 219字、すべて複合字）、8点版は全16条件で0。
英大小文字52×52組の kern 差は最大1から0。静的 Inter とは点列が異なるため曲線の外接矩形を比較。
Bold 最大2から1、Display Regular の hookabove_compact は両版とも1.451。外接矩形だけでは
全輪郭の一致は保証できない。空字形を含む2,937個の静的送り幅差は両版とも最大1。

### gvar の内訳

和文マスター 8,326,450、2軸 10,011,754、YAKU 10,178,478、Micro 10,361,122 バイト。
下表は2軸版と各段の追加分。明示点は IUP で省略されなかった点。

| 対象 | 軸 | タプル | 輪郭・部品の明示点 | 仮想点 |
| --- | --- | ---: | ---: | ---: |
| 和文 | wght | 33,098 | 2,704,784 | 34,552 |
| 和文 | opsz | 16,596 | 185,976 | 31,712 |
| 和文 | opsz×wght | 146 | 0 | 146 |
| Inter | wght | 20,360 | 218,556 | 76,648 |
| Inter | opsz | 2,918 | 30,571 | 11,014 |
| Inter | opsz×wght | 20,355 | 214,664 | 75,670 |
| YAKU 追加 | YAKU | 84 | 0 | 168 |
| YAKU 追加 | opsz×YAKU | 84 | 0 | 168 |
| Micro 追加 | opsz | 15,170 | 0 | 30,340 |
| Micro 追加 | opsz×YAKU | 84 | 0 | 168 |

和文の opsz は移動する輪郭ごとに1点。幅がウェイトで変化する46個のうち44個に
仮想点の交差項が残り、輪郭の交差項は0。YAKU と Micro は整数の仮想点移動のみ。

### 第4段

halt 適用後の「。」は YAKU 50 / 83 / 100、全ウェイトで opsz 8 / 14 / 32 ごとに
1,073 / 1,033 / 947。旧 Micro と全19,558個×72条件で照合。和文の送り幅と全字の
Micro 追加量（8 − 14）は一致。Inter は旧 HVAR の補間と新しい direct の丸め済み幅の差が
延べ16,068件（±1）。下表は各 YAKU 値で共通の不一致グリフ数。

| opsz | 100 | 200 | 300 | 400 | 500 | 600 | 700 | 800 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 8、14 各 | 0 | 217 | 0 | 0 | 143 | 343 | 439 | 0 |
| 32 | 563 | 352 | 165 | 0 | 188 | 491 | 694 | 619 |

### 第5段

direct の合成前データをレイアウトと縦原点の入力にし、調整済みマスターの gvar から
輪郭・横送りを展開。合成は scale 1、baselineOffset 0。公式静的 Inter と既存のパッチを使う。
旧版16本と横・縦送り幅、欧文全点、GSUB / GPOS / GDEF / BASE / cmap / name が一致。
vmtx の上余白は輪郭に連動して変化。縦原点は延べ6,692件で±1、vhea の最小上下余白は最大1変化。

| wght | 100 | 200 | 300 | 400 | 500 | 600 | 700 | 800 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 新字形と Noto の最大差（両サイズ） | .5 | .9727 | .9579 | .5 | .9702 | .9898 | .9575 | .5 |
| Display の位置込み最大差 | .9498 | 1.4043 | 1.4031 | .9497 | 1.3836 | 1.4320 | 1.4019 | .95 |
| 旧表示位置と新の差が3の字数、Normal | 0 | 746 | 1493 | 1553 | 891 | 1142 | 604 | 0 |
| 同 Display | 0 | 133 | 155 | 36 | 285 | 104 | 183 | 0 |

旧の表示位置は x − xMin + lsb。旧の加工前後から求めた tracking と glyphSpacing の合計を
最終単位に丸めて旧輪郭に足し、新旧の輪郭差と旧 lsb の丸め差を分離した。最大差3の点で、
輪郭側1＋左余白側2は Normal 5,909件、Display 81件。輪郭側2＋左余白側1は
Normal 520件、Display 815件。輪郭側には旧の二重丸め、新の補間と Display 整数移動を含む。
版番号は0.8.1のまま。

## 再現手順

旧静的版がある場合は初回だけ退避する。既存の direct（work、masters、VF）がある場合は
direct 生成を省く。旧版との比較には保存した ttf-0.8.1 と delivery/inter-2048/micro が必要。

```sh
export PYTHONPATH=src
test ! -d dist/ttf || test -e dist/ttf-0.8.1 || cp -R dist/ttf dist/ttf-0.8.1
.venv/bin/python -m font.variable_direct
.venv/bin/python -m font.noto_master
.venv/bin/python -m font.variable_inter
.venv/bin/python -m font.variable_inter --masters 7
.venv/bin/python -m font.variable_yaku
.venv/bin/python -m font.variable_micro
.venv/bin/python -m font.build --jobs 4
.venv/bin/python scripts/verify_noto_master.py
.venv/bin/python scripts/verify_noto_master.py dist/variable/v2/GenInterfaceJP-VF.ttf
.venv/bin/python scripts/verify_inter_masters.py
.venv/bin/python scripts/verify_tracking.py
.venv/bin/python scripts/verify_static_master.py
.venv/bin/python scripts/verify_coretext.py  # macOS、Swift
.venv/bin/python -m pytest -q
```

和文は `dist/variable/master/`、8点版は `dist/variable/v2/`、比較版はその下の `seven/`。
`verify_static_master.py` の末尾は（輪郭側の差、左余白側の差）ごとの件数。

## 守ること

- リリースはドラフトまで。`gh release create` には `--draft`、`make npm-publish` は実行しない。
- `git push origin main` は人間の指示があるまで行わない。作業は `codex/variable-ufo-experiment` で進める。
- README などの jsDelivr の URL は `@latest` のまま。
- パイプラインを変えたら `docs/ARCHITECTURE.md` と `docs/ARCHITECTURE.ja.md` を両方更新する。

## 関連するもの

- `scripts/weight_editor.html` と `font.weight_editor`: 和文の両端を動かして Inter のカーブで中間を決める案を試すためのエディター。
  今回の方針(カーブは和文基準、静的版の太さは不変)では使わない。残すか外すかは未定。
- Draft PR: https://github.com/yamatoiizuka/gen-interface-jp/pull/40
