# Gen Interface JP 可変版の配信

[English](VARIABLE_DELIVERY.md) · [設計と検証結果](VARIABLE_MASTER_DESIGN.ja.md)

## 生成と配信

リポジトリ直下で `uv sync --frozen --extra dev` を実行し、目的に合わせて次のターゲットを選ぶ。

| コマンド | 生成物 |
| --- | --- |
| `make variable` | `dist/variable/` の two-axis、yaku、micro に各 TTF と WOFF2 |
| `make variable-webfont` | 上記に加え、`dist/variable/micro/webfont/` に vf.css と WOFF2 132本 |
| `make preview` | 静的版16本と可変版を含むデモサイト。事前に `npm ci --prefix site` を実行 |

Pages はサイトの lint 後に `make preview` を実行し、pytest で生成物を検証する。
`make preview` が呼び出す `make site` は可変版の Web フォントを生成し、`site/dist/variable/` に同梱する。
Reading と Web Fonts では静的版を jsDelivr から、可変版をこのディレクトリから読み込む。

可変版を別途配信するには、vf.css と全132本を同じディレクトリに置く。
次の例では、そのディレクトリを CSS から見て `./variable/` に配置する。

```css
@import "./variable/vf.css";

body {
  font-family: "Gen Interface JP VF", sans-serif;
  font-weight: 400;
  font-optical-sizing: none;
  font-variation-settings: "opsz" 14, "YAKU" 83;
}
```

2048 UPM。既定は Thin（wght 100）、CSS の通常ウェイトは400。
wght は100〜800。opsz は2軸版と YAKU 版で14〜32、Micro で8〜32（既定14）。
YAKU は50〜100（既定83）。軸で約物を調整するときは ss09 を切る。
分割版では異なるファイルにまたがる合成やカーニングを保証できない。

## 縦組みとブラウザ

縦の対象は静的版の `vhal` に従う。横だけに効くのは「！？；＂＇＾｀」の7字。
縦だけに効くのは U+2027、U+2329/U+232A、U+FF5C と U+FE10〜FE48 の対象縦字形。
`vert` を切った素の「・」の縦送りは opsz 14 で YAKU によらず1589。

YAKU 版と Micro の `vhal` は GPOS `vert` 適用後の残りを詰めるため、単独では既定83以外で半角にならない。
両者は GDEF の負側・正側の YAKU 領域を共有するが、丸めは別々に行う。
66.5 では HarfBuzz の送り・縦位置が静的版の `vhal` と最大1単位違う。
たとえば 400/14 の「（」の送りは964に対して965になる。

macOS の Playwright WebKit 27.2 では、静的 Regular と Micro の両方で
`font-feature-settings: "vhal"` の有無による描画差はなかった。
100 CSS px、400/14、画面倍率2で「（」を4字並べた先頭と末尾の上端は
静的版が63と343px、Micro は YAKU 50・83・100 とも48と280.5px。
「（あ」の「あ」も動かず、`text-spacing-trim: trim-start` は未対応だった。
実機 Safari は未測定。Safari では Micro の縦組みは83%固定で、`vhal` も行頭の詰めも
効かない前提で使う。横組みでの `vhal` 強制は保証外。

Chromium 156 で「（東）、東。「東」・東」に `trim-start` を指定すると、
100px、wght 400、opsz 8・14・32 のいずれも YAKU 50.1〜75.0 では行頭の開き丸括弧と
閉じかぎだけが詰まり、75.1〜100 では行中の閉じ丸括弧と開きかぎも詰まった（0.1刻み）。
50 は元から半角。境目は文字列とブラウザに依存する。

Chromium では Thin 以外で縦原点がずれる。Noto Sans JP Variable でも同様。厳密な縦位置が必要なら静的版を使う。
