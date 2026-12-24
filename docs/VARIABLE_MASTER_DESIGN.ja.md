# 設計: 和文は Noto の 2 マスター、欧文は Inter の 7 マスター

状態: 設計確定、未実装。2026-12-24 時点の `codex/variable-ufo-experiment`(コミット `366a048` まで)を前提にしている。
この文書だけで実装を始められるように、決定事項・根拠の数値・再現手順・未決事項をまとめる。

## 決定事項

1. **和文は Noto Sans JP Variable の一番細い形と一番太い形の 2 つだけを持つ。**
   拡大・縮小・移動を一度に計算し、丸めは 1 回にする。これを「調整済み Noto 和文 Variable」と呼び、和文の唯一のマスターにする。
2. **静的版の太さは変えない。** 各ウェイトが使う Noto の wght(100 / 270 / 355 / 465 / 575 / 690 / 800 / 900)と、
   欧文の Inter の範囲(Thin = 125、ExtraBold = 775)は現行のまま。
3. **wght 軸のカーブは和文基準にする。** 名前付きの 8 ウェイトで、和文が静的版と同じ Noto の位置に来るようにする。
4. **欧文は Inter のマスターを 7 つ持ち、カーブの差を打ち消す。**
   Thin / ExtraLight / Light / Regular / Medium / SemiBold / ExtraBold。Bold だけ補間する。
5. **静的版の和文は調整済みマスターから書き出す。** 太さは変わらないが、丸めが 2 回から 1 回になるので座標が最大 1 単位動く。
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
        ├──────────────► Gen 可変 = これ + Inter の 7 マスター(InterVariable.ttf から書き出し)
        │                 wght のカーブは和文基準
        └─ 各ウェイトで書き出し ─► Gen 静的 = これ + 公式の静的 Inter
```

## 調整済み Noto 和文 Variable

### 輪郭

Noto の座標 `(x, y)`(1000 UPM、小数のまま)に対して次を一度に計算し、最後に 1 回だけ丸める。

```
x' = round(S × (U × x + s_g))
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

`scripts/prototype_noto_master.py` が、現行の 2 軸 VF の和文グリフをこの方式で置き換える。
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
| + ExtraLight, SemiBold(採用) | 7 | 0 | 0 | 0 | 0 | 0.2 |
| 全ウェイト | 8 | 0 | 0 | 0 | 0 | 0 |

- 7 つを採用する。Bold だけが補間になり、ずれは約 0.2 単位。
- これはカーブの差に Inter の変形量を掛けた計算値で、フォントを作って測ったものではない。典型的なグリフではこの半分ほど。
- 各マスターは `InterVariable.ttf` を `inter_weight(w)`(125〜775)と opsz 14 / 32 で書き出して作る。
- 輪郭と同じ補正を、送り幅(HVAR)とカーニング(GPOS / GDEF)にも入れる。
- 流用できるコード: `font.variable_direct` は Inter を 8 ウェイト × 2 光学サイズで書き出して可変フォントに組む経路をすでに持っている。
  `font.variable.build(grid, weight_map=…)` と `grid_model(tags, weights)` がマスターの位置とカーブを受け取る。
- サイズは未計測。Inter の変形データ(gvar)は現在 456,620 バイトで、wght 方向は 2 本 + opsz との交差 2 本。
  マスターを 1 つ足すと 2 本増える。7 マスターでは 2 本 + 2 本が 6 本 + 6 本になる。

## Gen 静的

1. 調整済みマスターを各ウェイトの Noto の位置で書き出す(丸め 1 回)。
2. 公式の静的 Inter と合成する。合成時の `scale` は 1.0、`baselineOffset` は 0 にする(調整はマスター側で済んでいる)。
3. Step 4 のパッチ(ss09、halt、vhal、vmtx)は現行どおり。

太さと送り幅は変わらない。和文の座標は最大 1 単位動くので、リリース時はバージョンを上げる。

## 実装の順序

各段で「完了の条件」を満たしてから次へ進む。

1. **`font/noto_master.py`(新規)**: 調整済みマスターを生成する。
   完了: 両端が Noto の正確な値から 0.5 単位以内(全グリフ)。送り幅が現行の静的版と全グリフ一致。
2. **可変版の和文を差し替える**: `variable_inter` の入力を調整済みマスターに変え、`quantize` と `regular_masters` を削除する。
   完了: 和文が 8 ウェイトで Noto の値から 1.5 単位以内(字形のみ、和文基準のカーブで)。
3. **カーブを和文基準にし、Inter を 7 マスターにする**。
   完了: 欧文が 8 ウェイトで静的 Inter から 1 単位以内(Bold を含む)。サイズと誤差を実測して記録する。
   サイズが問題になる場合に備えて、5 マスターの値も測っておく。
4. **YAKU と Micro の段を通す**: 変更は不要のはずだが、halt の YAKU 追従と軸端のテストが通ることを確かめる。
5. **静的版を調整済みマスターから書き出す**(`font/build.py`)。
   完了: 新旧の静的版で送り幅が一致、和文の輪郭差が 2 単位以内、欧文は不変。
6. **サブセットとサイトを再ビルドし、ドキュメントを更新する**(`docs/ARCHITECTURE.md` と `.ja.md` は必ず両方)。

## 検証

- 既存の Python テスト(現在 225 件)。`quantize` / `regular_masters` を前提にしたテストは置き換える。
- 可変版と静的版の比較は、輪郭の生の座標で行う。hmtx の左余白の値で位置合わせをしない(1〜2 単位のぶれが混ざる)。
- HarfBuzz と CoreText の両方で、100 / 250 / 400 / 600 / 800 の輪郭と送り幅が一致すること。
- 範囲外の wght(50、900)で和欧文がそろって端に固定されること。
- halt 適用後の約物の送りが YAKU 50 / 83 / 100 で一致すること。
- macOS Chrome での表示確認。軸端の変更(コミット `d035043`)以降、ブラウザでの確認は行っていない。

## 未決事項

- **Inter 7 マスターのサイズ**: 未計測。見積もりより大きく増える場合は 5 マスターと比べて判断する。
- **点の省略の許容差**: 0 か 1 単位か。和文で WOFF2 約 0.12 MB の差。
- **対象外の 91 グリフ**: Noto に同名のグリフが無い。ss09 の別字形などと思われるが未確認。扱いを決める。
- **hmtx の左余白と輪郭の左端**: 静的版では両者がトラッキングの半分(28 単位)ずれており、書き出し時の丸めでさらに 1 単位ぶれることがある。
  左余白の値を使うレンダラーと使わないレンダラーで表示位置が変わる可能性がある。挙動は未確認。マスターでどちらに揃えるかを決める。
- **サブセット合計**: 丸めなしの版では未計測。現行は Micro 版で 8,259,760 バイト。
- **name テーブル**: 可変版の ID 3 が `0.8.1;GenInterfaceJP-Thin` のままで静的 Thin と衝突する。ID 10 と一時軸の名前も残っている(未修正)。
- **CI**: ビルド済みフォントを見るテストは成果物が無いと skip される。

## 再現手順

リポジトリのルートで、開発用の依存と `vendor/fonts/` がある状態で実行する。`dist/` は git 管理外なので、別のマシンでは最初から作る。

```sh
export PYTHONPATH=src
python -m font.build --jobs 8          # 静的版と中間ファイル(dist/ttf, dist/intermediate)
python -m font.variable_direct         # 16 個の direct マスター
python -m font.variable_compact --raw-only
python -m font.variable_delivery
python -m font.variable_inter          # 現行の 2 軸 VF
python -m font.variable_yaku
python -m font.variable_micro
python -m webfont.variable --micro --jobs 6
python -m pytest -q

python scripts/prototype_noto_master.py 0   # 試作: 和文を Noto から直接。引数は点の省略の許容差
python scripts/estimate_inter_masters.py    # Inter のマスター構成ごとの見積もり
```

## 守ること

- リリースはドラフトまで。`gh release create` には `--draft`、`make npm-publish` は実行しない。
- `git push origin main` は人間の指示があるまで行わない。作業は `codex/variable-ufo-experiment` で進める。
- README などの jsDelivr の URL は `@latest` のまま。
- パイプラインを変えたら `docs/ARCHITECTURE.md` と `docs/ARCHITECTURE.ja.md` を両方更新する。

## 関連するもの

- `scripts/weight_editor.html` と `font.weight_editor`: 和文の両端を動かして Inter のカーブで中間を決める案を試すためのエディター。
  今回の方針(カーブは和文基準、静的版の太さは不変)では使わない。残すか外すかは未定。
- Draft PR: https://github.com/yamatoiizuka/gen-interface-jp/pull/40
