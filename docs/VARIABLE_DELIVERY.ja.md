# Gen Interface JP 可変版の配信

[English](VARIABLE_DELIVERY.md) · [設計と検証結果](VARIABLE_MASTER_DESIGN.ja.md)

## 生成と配信

リポジトリ直下で `uv sync --frozen --extra dev` を実行し、目的に合わせて次のターゲットを選ぶ。

| コマンド | 生成物 |
| --- | --- |
| `make variable` | `dist/variable/` の two-axis、yaku、micro に各 TTF と WOFF2 |
| `make variable-webfont` | 上記に加え、`dist/variable/micro/webfont/` に vf.css と WOFF2 132本 |
| `make preview` | 静的版16本とデモサイト。事前に `npm ci --prefix site` を実行 |

Pages は `make site` を使い、サイトは公開済みの静的版を jsDelivr から読み込む。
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
