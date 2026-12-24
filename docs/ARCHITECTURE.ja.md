# Gen Interface JP — アーキテクチャ

## 概要

Gen Interface JP はフォントビルドパイプライン (アプリ/UI なし)。`make`
ターゲット経由で vendor のソースから配布用 TTF / WOFF2 / npm 成果物を
生成する。各ウェイトは Python の 3 ステージを通り、最後に静的デモサイトが
公開済みの webfont パッケージを参照する。

```
┌────────────────────────────────────────────────────────────────────┐
│  Source                                                            │
│    vendor/fonts/Inter-4.1/extras/ttf/Inter-{Weight}.ttf            │
│    vendor/fonts/Inter-4.1/extras/ttf/InterDisplay-{Weight}.ttf     │
│    vendor/fonts/Inter-4.1/InterVariable.ttf                        │
│    vendor/fonts/Noto_Sans_JP/NotoSansJP-VariableFont_wght.ttf      │
└─────────────────────────────┬──────────────────────────────────────┘
                              │
        ┌─────────────────────▼──────────────────────────┐
        │  font/build.py  (ウェイトごとに 1 job)            │
        │                                                 │
        │   [1/3] Bake — font-baker, base-only            │
        │         Noto wght → static TTF                  │
        │         metadataMode=inheritBase                │
        │         output.upm=2048                         │
        │         (両ファミリーで共有)                     │
        │             ↓  以降ファミリーごと:               │
        │   [2/3] Proportionalise — proportional.py       │
        │      palt → hmtx + 約物 ss09                    │
        │         tracking (hmtx + normal family vmtx)   │
        │         + 極端な bbox の除去                    │
        │             ↓                                   │
        │   [3/3] Merge — font-baker                      │
        │         Inter (sub) + proportional Noto (base)  │
        │         subFont.excludeCodepoints で日本語慣習    │
        │         記号は Noto を維持                        │
        │         output.upm=2048, metricsSource=sub      │
        │         project version + manufacturer 刻印      │
        │         メモリ上で patch し 1 回だけ保存:        │
        │           coverage order, vmtx, ss09/halt/vhal, │
        │           default-ignorable cmap filler         │
        │         final cmap / glyph reference 検証        │
        │             ↓                                   │
        │   dist/ttf/  (ファミリー × ウェイトごとに TTF)    │
        │                                                  │
        └─────────────────────┬───────────────────────────┘
                              │
        ┌─────────────────────▼──────────────────────────┐
        │  webfont/build.py — unicode-range サブセット化    │
        │     google-japanese ストラテジー (デフォルト) →    │
        │     all.css + ウェイト別 CSS + WOFF2 チャンク      │
        │     dist/webfont/gen-interface-jp/              │
        └─────────────────────┬───────────────────────────┘
                              │
        ┌─────────────────────▼──────────────────────────┐
        │  release/build.py — パッケージング               │
        │     dist/release/github/   → GitHub Releases    │
        │     dist/release/npm/      → npm publish        │
        │     dist/release/webfonts/ → GitHub Pages       │
        └─────────────────────┬───────────────────────────┘
                              │
        ┌─────────────────────▼──────────────────────────┐
        │  site/  — Vite 静的デモサイト                     │
        │     jsDelivr (npm CDN) 経由で webfont を読込      │
        │     GitHub Pages へデプロイ                      │
        └─────────────────────────────────────────────────┘
```

## データフロー

### 1. フォントウェイトのビルド (`font.build`)

```
WEIGHTS の各ウェイトに対して:
  → font-baker bake: variable Noto → static TTF
                    (dist/intermediate/NotoSansJP-<Weight>-Inst.ttf)
                    inheritBase で designer/OFL/version を継承
                    weight だけを上書き。bake はファミリーに依存しない
                    ため、両ファミリーで再利用する
そのウェイトの FAMILIES 各ファミリーに対して:
  → Inter source を選択:
      - ExtraLight から Bold は vendor の static Inter/InterDisplay TTF
      - Thin と ExtraBold は InterVariable.ttf から static instance を生成:
          Gen Interface JP         : opsz=14, wght=125 / 775
          Gen Interface JP Display : opsz=32, wght=125 / 775
        生成後の static instance は usWeightClass 100 / 800 に戻し、
        公開ウェイト名の metadata が内部 wght 座標に引きずられない
        ようにする。
  → 共有 inst を読み込み、Noto Variable の baseline palt / vhal を active
    2048-UPM build grid へ scale して使う
  → ss09 約物を除き Noto の palt エントリを全量で焼き込み
    ss09 約物は 34% を base に焼き、66% を ss09 残差として保持
    (palt なしグリフはメトリクス維持)
  → make_proportional で palt → hmtx に焼き込み (ss09 約物は reduced_palt)
    palt/vpal/halt/vhal/vkrn を削除; 横方向の palt 残差と baseline vhal
    record を final ss09 用に保持し、縦方向の vpal/vkrn 挙動は公開しない
  → _apply_tracking で advance を広げ LSB を半分シフト
    kana / 句読点は reverse cmap で分類
    ただし family["trackingIgnore"] の連続・隙間なし記号は除外
  → normal family では Inter merge 前の Noto 中間 font に対し、
    和文縦組み glyph の vmtx advance に +9 設計 units を加える;
    Display は +0 のまま
  → _apply_glyph_spacing で family["glyphSpacing"] の個別調整を適用
  → _strip_extreme_glyphs で縦組み用繰り返し記号 〱-〵 を無効化
    (1000-UPM 設計値: yMax > 1200 / yMin < -400)
  → font-baker merge: Inter source + proportional Noto
                     subFont.excludeCodepoints = SUB_EXCLUDE_CODEPOINTS で
                     日本語慣習記号 (① Ⓐ ※ ◯ …) は Noto を維持
                     glyph-name collision (Inter U+0298 と Noto U+25CE が
                     共に `uni25CE`) も font-baker が自動 rename
                     family/weight を「Gen Interface JP …」に刻印
                     output.upm=2048 で Inter ネイティブグリッドを維持
                     metricsSource=sub で Inter 基準の hhea を採用
                     project version を name metadata に刻印
                     manufacturer / manufacturerURL を刻印
  → merge 後の TTF を一度だけ読み込み、メモリ上で patch して最後に 1 回
    保存する: まず GSUB/GPOS coverage を merge 後の glyph ID 順に正規化
    (fontTools reorderGlyphs) し、メモリ上の proportional Noto を基準に
    和文 vmtx を再スケール
  → final glyph 名に対して yakumono-only ss09 を生成: 横方向 alternate は
    palt 残差、縦組み form alternate は baseline vhal の全量を使う;
    optional spacing 無効時の縦組みは基本の全角ベタ組を維持
  → 同じ retarget 済み ss09 調整から GPOS halt / vhal を再生成し、Chromium の
    CSS text-spacing-trim を横組み・縦組みの両方で有効化; chws / vchw は
    意図的に生成しない
  → post-merge で U+200C、U+200D、U+FE00-U+FE0F に zero-width の
    default-ignorable 空 glyph を追加し、format 4 / format 12 cmap に載せる。
    Gen Interface JP に解決された絵文字兼用テキスト記号の直後に variation
    selector や ZWJ が来たとき、literal なコンポーザーが tofu 表示するのを防ぐ。
    format 14 UVS は変更しない
  → 保存後に再読込して final TTF の整合性を検証: .notdef が GID 0、
    maxp count、cmap target、composite component、GSUB/GPOS compile
```

`font.build --jobs N` はウェイトごとに 1 job を並列実行する。各 job は Noto を
1 回だけ bake し、その結果から選択された全ファミリーをビルドする。Makefile は
`FONT_JOBS ?= 8` を使うため、`make font` は 2 ファミリー × 8 ウェイトの TTF
matrix をウェイトごとに 1 worker で並列ビルドする。job は
`ProcessPoolExecutor` ではなく素の子インタプリタ (`src/parallel.py`) で実行する
(spawn 経路が macOS/pyenv でハングしたため、issue #33)。runner の実行中は
SIGINT / SIGTERM を遅延させる (`deferred_signals`): 受けたシグナルは記録して
安全な位置で確認し、起動済みの子を全て terminate・回収してから再送出する
(10 秒で終わらなければ kill)。記録したシグナルは子の失敗より優先し、失敗は
`__cause__` として残す。ハンドラの切り替えは必ず最後まで完了させる: 途中で
ハンドラが例外を送出しても (例えば別スレッドが受けた SIGINT も Python は
メインスレッドで処理する)、切り替えをやり直し、全てのハンドラを設定し終えて
から割り込みを再送出する。利用できる環境では呼び出しスレッドで
`pthread_sigmask` により両シグナルを保留して隙間をさらに狭めるが、
保証はそれに依存しない。子の失敗時も同じ後始末を行う。`webfont.build` は一時タスク
ディレクトリの存続期間全体でこの遅延を保持する。共有 Noto bake は
weight ごと、proportional intermediate は family と weight ごとに分ける。

### 2. Web 用サブセット化 (`webfont.build`)

```
dist/ttf/{family}/{family}-{weight}.ttf を読み込み
  → プランナーがストラテジー選択:
      google-japanese (デフォルト) — Google Fonts の日本語
                                   unicode-range スライスを再現
                                   (~120 チャンク)
      gen              — 手動設計のスライス計画
  → 各 (family × weight × slice) に対して:
      fontTools.subset → WOFF2 チャンク
      .nam ファイル → 人間可読のコードポイント一覧
  → スライスごとに `unicode-range:` 付き @font-face を生成
  → all.css (フルファミリー) + ウェイト別 CSS を出力
    npm / self-host 用に WOFF2 は相対 ./w/... URL で参照
  → manifest.json にサイズ / brotli サイズを記録
```

### 3. パッケージング & 公開 (`release.build`)

```
dist/ttf/ + dist/webfont/gen-interface-jp/ を要求
  → GenInterfaceJP-<version>.zip (TTF、全ウェイト × 両ファミリー)
  → webfont package を npm/      にコピー (package.json + README.md 同梱)
  → webfont package を webfonts/ にコピー (Pages 配信用ミラー)
  → バージョン固定の jsDelivr WOFF2 URL を持つ cdn/*.css を追加
  → manifest.json に version, tag, アセット URL を記録
```

## ビルドパイプライン (`font/build.py`)

### Stage 1 — variable から static へベイク

font-baker を Noto Variable に対して base-only で実行。wght 軸はファミリー
ごとのウェイト値に固定 (`Regular = 465`、`SemiBold = 690` のように非整数:
Noto の軸は非線形で、整数位置の太さでは Inter より細く見えるため目視で
合わせ込んだ値)。`output.metadataMode = "inheritBase"` で Noto の identity
レコード (designer / OFL / manufacturer / version) をそのまま通すので、
inst TTF は手動 save/restore なしにクリーンな出元メタデータを持って
Stage 2 に渡る。

この最初の段階で `output.upm = 2048` を指定する。Noto のソースは 1000 UPM
だが、Inter / Inter Display は 2048 UPM がネイティブなので、プロジェクト側の
spacing 作業に入る前に Noto intermediate を Inter のグリッドへ移す。これにより
final merge で Inter を 1000 UPM に丸め落とさずに済む。ここでは font-baker が
glyph order 全体をスケールする前提で、縦組み代替のような unmapped glyph も
palt record を持ちうるため対象に含める。

### Stage 2 — プロポーショナル化 + メトリクス調整

inst に対して 4 つのサブパスを in-place で実行:

1. **palt のベイク / 約物 ss09** (`proportional.make_proportional`) — palt 値は
   Noto Variable の baseline vendor palt から読み、Noto の 1000-UPM source
   grid から active 2048-UPM build grid へ scale する。Noto の Thin から
   SemiBold までは palt record が同一だが、Bold / ExtraBold では太ウェイト用
   FeatureVariation に切り替わる。Gen Interface JP では全 output weight で
   baseline palt の coverage と値を維持し、太ウェイトだけ kana / fullwidth
   Latin が急に詰まらないようにする。
   XPlacement / XAdvance を LSB / advance に加算しアウトラインをシフト。
   Noto の palt エントリは
   原則として全量で焼き込むが、`PALT_FEATURE_CHARS` の約物は分割する。
   palt 調整量の 34% を `hmtx` に焼き込んでデフォルトでもある程度
   詰まる base metrics にし、残り 66% は final の yakumono-only `ss09`
   stylistic set「約物半角」用に保持する。ss09 の UI 名は Windows Unicode
   name レコードのみ (en 0x409 / ja 0x411、`mac=False`) で書く —
   ofl-font-baker 0.4.8+ の「Mac name レコードを出荷しない」方針に合わせる。Noto の典型的な 1000-UPM source
   scale の `XAdvance=-500` 約物は 2048-UPM では `-1024` 相当になり、
   palt-off で `-348` が base advance に焼かれ、`ss09` 有効時に残り
   `-676` が適用される。runtime `vpal` は再生成せず、縦方向の `vkrn` も
   削除する。代わりに production build は Noto の baseline `vhal` を読み、
   縦メトリクスには base への焼き込みがないため、その全調整量を縦組み form
   の `.ss09` alternate に適用する。`ss09` / `text-spacing-trim` 無効時は基本の
   全角ベタ組を維持する。`make_proportional` では `palt`, `vpal`, `halt`, `vhal`,
   `vkrn` を削除するが、final merge 後に `ss09` と同じ横・縦の調整から新しい
   `halt` / `vhal` を生成し、Chromium の CSS `text-spacing-trim` を両方向で
   有効にする。`chws` と `vchw` は意図的に生成しない。palt なしグリフは自動的に
   sidebearing を詰めない; 後続の明示的な spacing ルールが触らない限り
   元の `hmtx` を維持する。
   `U+30FB` (・) は Noto では `U+2027` (‧) と同じ `uni2027` を共有して
   いるため、palt ベイク前に `uni30FB` として分離する。これにより `‧` と
   `・` は必要に応じて別々の optional spacing record を持てる。source palt と
   baseline vhal record はどちらも新しい `uni30FB` glyph へコピーし、split 後も
   横・縦の optional spacing を維持する。
2. **トラッキング** (`_apply_tracking`, `_apply_vertical_tracking`) — advance を `tracking` 分広げ、
   `tracking // 2` を LSB に加算してアウトラインを広がった枠の中央に
   配置。kana / 句読点はファミリー設定の `trackingKana` で別値。
   分類は reverse cmap 起点にする。これはユーザーが入力するコードポイント
   単位の方針なので、1 つの glyph が kana / 句読点コードポイントと非 kana
   コードポイントを共有する場合は kana 側の tracking 値を採用する。
   例外は漢字グリッドに揃える `U+3000` Ideographic Space、`U+FF0F`
   Fullwidth Solidus、`U+FF3C` Fullwidth Reverse Solidus。これらは kana
   tracking ではなく base tracking (normal family では `+30`) のままにし、
   advance を漢字に揃える。cmap に載らない GSUB alternate は従来通り
   tolerant な `uniXXXX` glyph 名 parse にフォールバックする。これらの値は
   1000-UPM 設計値として持ち、normal family では `+30` / `+45` を active UPM
   に換算して適用する。
   `trackingIgnore` も同じくコードポイント単位の方針なので、コードポイント /
   範囲を受け取り cmap で解決したグリフを完全にスキップする。デフォルトでは Noto の tracking stage で
   Box Drawing (`U+2500-U+257F`)、Block Elements (`U+2580-U+259F`)、
   2 点 / 中点 leader (`U+2025`, `U+22EF`)、半角中黒 (`U+FF65`)、`U+3030`、
   縦組み・互換 leader 形式 (`U+FE19`, `U+FE30-U+FE34`,
   `U+FE49-U+FE4F`)、two-/three-em dash (`U+2E3A`, `U+2E3B`)、全角
   low line (`U+FF3F`)、全角 macron (`U+FFE3`) を除外し、隙間なしで
   反復される記号のリズムを保つ。
   ユーザー向けコードポイント方針から glyph 名が必要な場合は、`uniXXXX`
   glyph 名 parse を信用せず cmap で解決する。Noto の Han glyph には
   `cidNNNNN` や post-substitution 名が含まれるため。
3. **個別グリフのスペーシング** (`_apply_glyph_spacing`) — palt + 一律
   トラッキングだけでは追い込めない稀なグリフのための手動レイヤー。
   ファミリー設定の `glyphSpacing` がコードポイント (または 1 文字) を
   1000-UPM 設計値の `(lsb_delta, rsb_delta)` ペアにマップし、適用前に
   active UPM へ換算する: `lsb_delta` は hmtx LSB と
   advance を同量増やし、`rsb_delta` は advance を右側だけ広げる。
   アウトライン座標は触らない。各エントリは特定グリフを特定の隣接リズムに
   対して個別チューニングする想定なので、慎重に追加すること。これも
   ユーザー向けコードポイント方針なので、対象 glyph は cmap から解決する。現在の調整値は
   `font/build.py` の `FAMILIES` を参照。小書きひらがな / カタカナは、
   palt 後に詰まり気味に見えるため、このレイヤーで左右に明示的な余白を
   足す。大半の小書き仮名は左右 15 units を基準にしつつ、カタカナの
   小書き「ィ」「ャ」や、ひらがなの小書き「ょ」などは見え方に合わせて
   個別値を持つ。`U+30FB` (・) を含む約物はここでは扱わない: tracking は
   通常どおり通し、palt の 34% は既定で base に焼き込み済みで、残りの詰めを
   明示的な `ss09` feature が担う。
   normal family ではさらに `verticalTracking = 9` 設計 units を、merge 前の
   Noto 中間 font 上の和文 vertical-body glyph に適用する。これは
   `vmtx.advanceHeight` だけを増やし、top sidebearing / 縦 origin は動かさない。
   縦組みの表示箱は維持したまま、縦方向の送りだけを少し広げる。Display
   family は `verticalTracking = 0` のまま。
4. **bbox 除去** (`_strip_extreme_glyphs`) — 下記 [垂直メトリクス] 参照。

### Stage 3 — Inter とマージ

font-baker のマージモード: Inter が sub、プロポーショナル Noto が base。
`subFont.excludeCodepoints = SUB_EXCLUDE_CODEPOINTS` で日本語慣習として
Noto 由来で残したい記号 (`①` `Ⓐ` `※` `◯` …) を列挙すると、font-baker は
マージ前に Inter の cmap から該当エントリを剥がし、base のグリフを生かす。
font-baker はさらに **クロスコードポイントなグリフ名衝突** も自動検出する:
Inter の U+0298 (`ʘ`) と Noto の U+25CE (`◎`) は両方 `uni25CE` という
glyph 名で出荷されているため、放置すると Inter 側が `◎` を上書きしてしまう。
font-baker は sub のほうを `uni25CE.sub` にリネームし、base のグリフを温存
する。この 2 段で、直接重複と命名衝突の両方を、こちら側で cmap を手術せず
にカバーできる。

`output.upm = 2048` で final TTF でも Inter のネイティブ座標グリッドを維持し、
`output.metricsSource = "sub"` で merged の hhea / OS/2 包絡線を Inter 側に
揃え、欧文のメトリクスが行高を駆動する。`BASELINE_OFFSET = 25` は 1000-UPM
設計値で、2048-UPM build では `51` として Noto を上に持ち上げる。これにより
CJK 漢字が Latin の caps と光学的に同じベースラインに乗る。`SCALE = 0.925` は
UPM 変換ではなく光学的な CJK デザインスケールとして残し、CJK 1 文字の幅が
Inter の cap-height と揃うように Noto を縮める — 欧文/CJK 混植で CJK を少し
小さくして釣り合いを取る、という慣例的な配分。

merge 後は和文の縦書き body metrics も再計算する。Noto 由来の `vmtx`
advanceHeight は `SCALE` で縮小し、top sidebearing は merge 前の縦 origin に
同じベースライン基準の transform (`originY * SCALE + BASELINE_OFFSET`) を
掛けた位置から逆算する。これにより、アウトラインだけが縮小されているのに
縦組みの仮想ボディが元の 2048 正方のまま残る状態を避ける。merge 前の
source `vmtx` advance に入っている縦方向 tracking も同じ scale で引き継がれる。
ASCII Latin は
元の vertical metrics を維持し、かな / CJK / 全角 / 和文約物 / vertical-form
alternate だけが Noto scale に追従する。font-baker が merge 時に Noto/base
glyph を rename した場合は、final glyph と source glyph を共有 Unicode
codepoint 経由で対応付け、source 側の値から計算した metric を final の
renamed glyph に書き戻す。

`output.version` は共有 helper `project_metadata.project_version()` 経由で
`pyproject.toml` から読み、final TTF の nameID 5 と nameID 3 に
release zip / npm package / site metadata と同じ project/release version を
刻印する。OpenType の version 比較では先頭の `major.minor` numeric prefix
だけが使われるため、`1.2.3` のような project version は name string には
残り、`head.fontRevision` は numeric prefix の `1.2` 相当になる。
`output.manufacturer = "Yamato Iizuka"`、`output.manufacturerURL =
"https://yamatoiizuka.com"` でリリース TTF の nameID 8 / 11 を刻印。
merge 後は final TTF を一度 fontTools で reload/save し、GSUB/GPOS coverage を
最終 glyph order に合わせて正規化する。その後、merge 前に codepoint keyed で
保持した横方向 record と baseline-vhal の縦方向 record から、最小 runtime
`ss09` 挙動を final cmap / glyph order に対して生成する。encode された縦組み
form は final cmap、unmapped vertical alternate は glyph 名 fallback で retarget する。
これは `U+FF40` (｀) のように、Noto では `U+2035` と同じ `uni2035`
を共有するが、Inter 側の `U+2035` と衝突して merge 後に
`uni2035.orig` へ rename される glyph で必要になる。この final install は
merge 後に行うため、保持していた残差 record も `SCALE` で換算し、live `ss09`
alternate が光学スケール済みの Noto base と揃うようにする。retarget 済みの
横・縦の値は GPOS SinglePos `halt` / `vhal` としても生成し、Chromium の CSS
`text-spacing-trim` を両方の writing mode で有効にする。contextual `chws` /
`vchw` は生成しない。

### ローカルでの可変フォント試作

開発用依存関係をインストールした環境で順番に実行する。

```sh
PYTHONPATH=src python -m font.variable
PYTHONPATH=src python -m font.variable_export
PYTHONPATH=src python -m font.variable_size
```

現行の TTF 16 本を入力マスターとして、`wght`（100〜800、既定値 400）と
`opsz`（14〜32、既定値 14）の 2 軸を持つ 1 本のフォントを作る。
横方向の原点をそろえ、補間できないグリフは調整済みウェイトの Inter Variable
から作り直す。GSUB は Regular のものを共有する。次に ofl-font-baker の
インスタンス化とメタデータ調整の関数で VF から静的書体を書き出し、現行版と
比較する。輪郭の比較では複合グリフを展開し、左サイドベアリングに応じて
原点をそろえる。最後に光学サイズを固定した 1 軸フォント 2 本との容量差を
フルセットの TTF と WOFF2 で測る。出力先は `dist/variable/final/`。
fontTools と baker の内部 API を使う試作で、リリース工程からは独立している。

#### 元の可変フォント 2 本から共通マスターを生成する場合

```sh
PYTHONPATH=src python -m font.variable_direct
PYTHONPATH=src python -m font.variable_export --direct
PYTHONPATH=src python -m font.variable_size --direct
```

最初のコマンドは元フォント 2 本とプロジェクト設定からビルドする。
Inter Variable は両光学サイズの全 8 ウェイト（両端は 125 と 775）で取得し、
Noto Sans JP は調整済みの各ウェイトを両ファミリーで共有する。
既存の字間調整、合成、レイアウト処理を `dist/variable/direct/` 内で実行する。
`masters/` 内の TTF はそのまま使える静的版であり、同時に
`GenInterfaceJP.designspace` に記録する 16 地点のマスターでもある。
可変版は同じ地点の定義をメモリ上で参照し、輪郭が補間できなければ停止する。
原点の調整と補間範囲の設定は Python 側で行う。マスターはコンパイル済みの
TTF で、編集用の Glyphs や UFO ソースを用意する必要はない。

次のコマンドは統合した可変版から `static/` に再度書き出し、共通マスター、
現行版（`dist/ttf/`）、再書き出し版の 3 組を相互に比較する。
現行版を必要とするのは比較時のみ。最後のコマンドは統合版と光学サイズを
固定した 2 本の容量を測る。テストでは全マスターの参照先がリリース用
ディレクトリから独立していることを確認する。

#### 可変版の軽量化実験

共通マスターの生成後に `PYTHONPATH=src python -m font.variable_compact`、
`PYTHONPATH=src python -m font.variable_size --compact` の順に実行する。
出力先は `dist/variable/compact/`。既定は Thin（100）。Gen のウェイト調整と
Noto の軸変換を avar にまとめる。単純グリフで、ウェイト差分が 7 地点分あり、
左右の仮想点が固定で、両端補間の丸め後の座標差が各地点で最大 4 単位以内
（2048 UPM）なら終点の差分だけを残す。光学サイズ差分と交差項は保持する。
HarfBuzz の横送り幅を全 16 共通マスターの全グリフと照合する。上限は光学サイズを
補間する前のウェイト差分に対するもの。輪郭とサイドベアリングは変わりうるため、
静的版には引き続き共通マスターを使う。

#### Inter Variable と Google Fonts 準拠の配信試作

採用候補は下記の 2048-A-exact を入力にした 5.98 MB の WOFF2。
直接入力版のマスターを残し、`PYTHONPATH=src python -m font.variable_inter`、
`PYTHONPATH=src python -m webfont.variable --jobs 6` の順に実行する。
Inter 4.1 の輪郭・送り幅・位置調整を 125〜775 に制限して取り込み、和文の補間基準を Regular に移す。
補間した Regular が静的 Regular マスターから 6 単位以上ずれるグリフはビルド時に判定し、そのマスターを既定の輪郭として持たせる。
配信用の `vf.css` と WOFF2 132個は `dist/variable/delivery/inter-2048/webfont/`
に出力する。日本語120区画はリポジトリに固定した Google Fonts の分割定義を使う。
Noto Sans JP v57 と同じ順序で欧文などの重複する4区画を続け、Gen 独自の文字を
末尾8区画に収める。グリフ名と縦組み用データを保持する。利用範囲は
`wght` 100〜800 と `opsz` 14〜32。和欧文の軸を同期する CSS は不要。
Gen の 100 と 800 は和欧文共通の軸端なので、範囲外のウェイトは和欧文そろって端に固定される。
静的版のリリースと配信経路は変更しない。[計測結果と制約](VARIABLE_DELIVERY.md)も参照。

Vite 起動時に生成済みの `vf.css` があると、CSS と参照先の分割ファイルを
`./variable/` から配信し、サイトのビルドにも含める。Web Fonts では
2 軸を操作でき、Reading では可変 2 軸と静的 2 ファミリー各 8 ウェイトを切り替えられる。
Reading、Web Fonts、Type Tester ではホバー、フォーカス、選択時に表示文に必要な
サブセットを読み込み、完了まで元の書体を保つ。単字の送り幅が同じでも、
分割位置の違いでカーニングに差が出ることがある。
CSS がない環境では公開済みの
静的フォントのみを表示する。

#### オプションの約物幅軸

`font.variable_inter` の後に `PYTHONPATH=src python -m font.variable_yaku`、
`PYTHONPATH=src python -m webfont.variable --yaku` を実行する。
試作は `inter-2048/yaku/` に出力し、分割版の CSS がある場合は LP が優先して使う。
横組み ss09 の置換元から全角記号 〒＃＄＆＊￥ を除いた 42 文字に
YAKU 軸（50〜100）を追加し、既定の 83 では従来の Gen の幅を保つ。
横方向の仮想点と HVAR の送り幅だけを変え、opsz との交差項で両端の
トラッキングを相殺する。50 では半角、100 では全角にする。
ss09 を明示すると従来の代替グリフが優先される。
GPOS `halt` の値には YAKU の移動を打ち消す変分を持たせ、どの YAKU 値でも
halt と Chromium の `text-spacing-trim` が同じ半角幅になるようにする。
Micro 段はその変分に交差項の分を追加する。
`tests/test_variable_yaku.py` で送り幅、字面の範囲、仮想点の変化、halt を検証する。

#### 小サイズ向けの Micro 試作

`font.variable_yaku` の後に `PYTHONPATH=src python -m font.variable_micro`、
`PYTHONPATH=src python -m webfont.variable --micro` を実行する。Vite は
`inter-2048/micro/webfont/` に CSS があると、この版を優先する。
opsz は既定値 14 のまま下限を 8 に拡張する。正規化後の負側に和文の横方向の
仮想点と HVAR の差分を追加する。8 での追加量は漢字系が 27/2048 em、
かな・約物系が 40/2048 em で、左右にほぼ等分する。対象約物 42 文字については
YAKU 50 と 100 で追加量を相殺する。14 未満の Inter の字形と位置は 14 のまま。
`tests/test_variable_micro.py` で送り幅と補間を検証する。

#### 入力プロファイルと過去の比較

`font.variable_direct` の後、`PYTHONPATH=src python -m font.variable_compact --raw-only`
と `PYTHONPATH=src python -m font.variable_delivery` を順に実行する。
既定の 2048 A 版の TTF と WOFF2 は `dist/variable/delivery/2048-A-exact/` に出力する。
全ウェイトの差分を含む 2048 UPM の入力からメモリ上で中間差分を削減し、
14.07 MB 版の保存と再読込を省く。Inter の 2048 UPM を維持し、座標の
スケール変換は比較用の 1000 UPM 版だけで行う。

A は欧文の高精度設定（Strict）を維持し、対象欧文以外の節点と IUP の
許容誤差を従来の 2.048 倍の 3.584 と 5.12 に設定する。B は 1.75 と 2.5
を維持する。対象欧文以外では微小な軸間の丸め補正を省き、光学サイズによる
一律の横移動は合成グリフの部品に使われていない場合に限り仮想点に移す。
全設定で post 形式 3 を使い、既定のウェイトは 100 とする。

`--compare` で従来の 2048 A、2048 B と 1000 UPM の欧文精度 4 設定も生成する。
`PYTHONPATH=src python -m font.variable_export --delivery` は A の
静的版 16 書体を試験用に出力し、現行版との横送り幅を検証する。
リリース工程は変更しない。[測定結果](VARIABLE_DELIVERY.md) に全 16 地点の
実測値と Canvas 比較の再現手順を掲載している。

既定の 2048-A-exact は A の輪郭許容誤差を維持し、ウェイト項と光学サイズとの
交差項それぞれで、左右の仮想点の x 差分の差が線形補間で正確に再現できる場合だけ
中間節点を削除する。左右が同量動く場合は引き続き圧縮できる。
書き出し時は `advances.json` に比較結果を記録し、可変版と静的書き出し版の
横送り幅が 16 地点のいずれかで異なる場合はエラーにする。現行静的版との
差は別途記録する。

#### 和文ウェイト エディター

```sh
PYTHONPATH=src python -m font.weight_editor
python3 -m http.server 8080 --bind 127.0.0.1
```

`http://127.0.0.1:8080/scripts/weight_editor.html` を開く。Inter Variable の
100〜800 と Noto Sans JP を組み合わせ、和文の Thin と ExtraBold を Noto の wght
換算で動かせる。中間ウェイトの和文は、Inter 自身のウェイトカーブに沿って両端の間に
置かれる。Regular は両端の中点か、チェックを外せば個別の値にできる。各行の下段に
現行リリースの対応を並べて表示できる。

ビルド手順は、Noto の Thin と Black の外側まで届く線形の `JPWT` 軸を持つ和文
フォントを書き出すので、両端を外挿できる。縮小率・ベースライン・トラッキングは
CSS で当てている。字間は近似で、フォントは `dist/variable/weight-editor/` に置く。
エディターが使う定数はすべて `editor.json` から読み、その値はビルド手順が
`font.build` と 2 つの元フォントから取り出す。

#### 編集用 UFO を使う試作

下の最初の 2 コマンドは初回のみ実行し、既存の編集データは上書きしない。
Inter 4.1（9221beed3）のアーカイブを取得してチェックサムを照合し、uv と
Python 3.11 の別環境に上流のロックファイルからビルド用依存関係を導入する。
`dist/variable/ufo/inter-9221beed3/build/ufo-editable/Inter-Roman.designspace`
が参照する 6 マスターを編集する。再ビルドは複製した UFO にコンポーネント
分解フィルターを適用し、Inter の Makefile で静的版と可変版を作る。

`dist/variable/ufo/noto/` 内の UFO は同梱 VF の 100 と 900 から復元した
編集用の輪郭データ。公式配布 UFO ではない。両端で互換性のある単純な二次曲線を
使い、幅・グリフ名・文字集合を維持する。読み込み時に補間点を丸めず比較し、
元のレイアウト・メトリクス変動・未編集グリフの gvar を保持する。編集した
グリフだけ整数座標に丸めて差分を作り直す。`tests/test_ufo.py` で小さな
サブセットの無変更時の往復と、点を移動した場合を検証する。

`font.ufo_build` は `dist/variable/ufo/` 内で 2 系統を生成する。
`release-static/` では 200〜700 にヒンティング済み Inter 静的版、両端に
調整済み Inter VF インスタンスを使用する。可変版用の `masters/` は全地点で
Inter VF から生成する。配布用の静的版は地点によって輪郭の点数が変わるため、
そのまま全地点を可変版の補間用マスターにはできない。編集用 UFO も Git 管理外の
ため、ビルドディレクトリを掃除する前に別の場所に保存しておく。

```sh
sh scripts/prepare_inter_ufo.sh
PYTHONPATH=src python -m font.noto_ufo export
# Rebuild after editing
(cd dist/variable/ufo/inter-9221beed3 && build/venv/bin/python ../../../../scripts/inter_ufo.py)
PYTHONPATH=src python -m font.noto_ufo rebuild
PYTHONPATH=src python -m font.ufo_build
python scripts/compare_fonts.py dist/ttf dist/variable/ufo/release-static
```

## プロポーショナルメトリクス (`font/proportional.py`)

CJK フォントは全角がデフォルト: 全グリフがアウトライン幅に関係なく同じ
em-square を占有し、`palt` GPOS が runtime に kana / Latin を光学的に
詰める。`palt` を有効にしないアプリ (Adobe の和文コンポーザー、ブラウザ
フォールバック、CJK を等幅扱いするレイアウトエンジン) では live の調整が
効かない。Gen Interface JP では多くの palt を `hmtx` に焼き込み、optional
約物にも reduced palt 分を base に焼くことで、palt 無効時も完全な等幅
フォールバックにならないようにする。

`make_proportional` は `palt` 値を static の `hmtx` に焼き込む。
`reduced_palt` に渡したグリフは record の `reduced_palt_scale` 分だけを base
metrics に焼き込み、build は残差を codepoint 単位で保持して Inter merge 後の
yakumono-only `ss09` として生成する (live `palt` としては公開しない)。本プロジェクトでは
`RUNTIME_PALT_BASE_SCALE = 0.34` を使うため、palt-off の約物はすでに部分的に
詰まり (2048-UPM build grid 上の典型的な `-1024` palt advance なら `-348`)、
`ss09` を有効にすると従来の Noto full palt 目標まで到達する。
production build では横方向の `ss09` target に `PALT_FEATURE_CHARS`
(48 文字) を使う。縦方向 coverage は Noto baseline `vhal` record から直接得る。encode
された record は codepoint、unmapped vertical alternate は glyph 名で保持する。
Noto の `vpal` / `vkrn` 挙動は final runtime surface へ持ち込まない。
これにより、焼き込み済みの kana / Latin に palt が二重適用されることを
避けながら、optional 約物 spacing は横・縦の `ss09` に集約する。
TrueType アウトラインのみ対応 (palt のベイクは `glyf` に書き戻すので
CFF は対象外)。
Inter との merge では base 側 glyph が rename されることがあるため、
ビルドは merge 前に横方向の残差と encode 済み vhal record を codepoint 単位で保持し、merge 後の
final cmap / glyph order に対して retarget する。この codepoint retarget は
final cmap に encode された glyph だけが対象で、cmap に載らない alternate を
merge rename 後も残す必要がある場合は `_retarget_named_adjustments` の
named fallback が担当する。final record には Noto optical scale
(`SCALE = 0.925`) をこの時点でだけ掛ける。
pre-merge の `palt_data` は active UPM grid のままにし、焼き込み
base metrics は merge 時に一度だけ scale
される。

`_remove_prop_features` は GPOS を 2 段で歩く: FeatureRecord の削除と、
それに対応する LangSys インデックスの再マップ。レコード削除は後ろの全
レコードのインデックスを動かすので、各 LangSys の `FeatureIndex` 配列を
生き残ったレコードに対して再キーする必要がある。feature 削除後は、どの
生存 feature からも参照されない lookup だけを pruning する; 共有 lookup は
残す。横方向の `kern` は GPOS に残し、`vkrn` は削除するため、default の
縦組みは基本ボディグリッド上で組まれる。optional 約物は GSUB 側で扱う:
`_install_ss09_punctuation_feature` が従来の palt 残差から横方向 `.ss09` metric
alternate を作り、baseline `vhal` から縦組み form の `vmtx` delta を持つ
alternate を作って、UI 名「約物半角」の `ss09` stylistic set を生成する。
既存の横方向 PairPos kerning は `.ss09` alternate にも拡張するため、substitution
後も `kern` は効き続ける。横方向 alternate は元 glyph の `vmtx` record を
コピーし、縦組み form alternate は vhal の advance / placement 全量を適用する。
`ss09` を追加した後は GSUB `FeatureList` を
`FeatureTag` 順に戻し、LangSys の feature index を再マップする。lookup order
は変更しない。

## 垂直メトリクスと Illustrator のテキストボックス問題

### 背景

Illustrator では、CJK グリフを含むフォントは強制的に **Japanese コンポーザー**
で扱われ、行送りが「ポイントサイズ × 固定倍率(170%前後)」になる。
Inter の Latin 専用挙動 (各行のグリフに応じた行高動的調整) はフォント側
から制御不能 (Illustrator の仕様)。

ただし、**テキストフレームの自動サイズ**は `head.yMax` / `head.yMin` を
参照しているため、ここを縮められれば少なくともテキストフレームの上下
余白は小さくなる。

### 削除するグリフ

`_strip_extreme_glyphs` は縦組み用イテレーションマーク `U+3031-U+3035`
を明示的に無効化し、さらに `yMax > 1200` または `yMin < -400`
という 1000-UPM 設計グリッド上の閾値に該当するグリフも無効化する。実際の
比較前に active UPM へ換算するため、2048-UPM build ではおよそ
`yMax > 2458` / `yMin < -819` になる。Noto Sans JP で bbox の外れ値に
なるのは全形の縦組み用イテレーションマークと `vert` / `vrt2` 代替。
上半分/下半分の名残 (`〳〴〵`) は bbox としては外れ値ではないが、横組み
テキスト内で Adobe の Japanese コンポーザーを混乱させるため、コードポイント
指定で削除する。

| Glyph | Codepoint | 削除理由 |
|---|---|---|
| `uni3031` 〱 | U+3031 | 縦組み用繰り返し記号 |
| `uni3032` 〲 | U+3032 | 縦組み用濁点付き繰り返し記号 |
| `uni3033` 〳 | U+3033 | 縦組み用繰り返し記号の上半分 |
| `uni3034` 〴 | U+3034 | 縦組み用濁点付き繰り返し記号の上半分 |
| `uni3035` 〵 | U+3035 | 縦組み用繰り返し記号の下半分 |
| (vert alternate) | (unmapped) | `uni3031` の vert/vrt2 代替 |
| (vert alternate) | (unmapped) | `uni3032` の vert/vrt2 代替 |

スロット自体は残してアウトラインを空にするので GSUB / GPOS のインデックス
は崩れない。cmap エントリは落とすので、コードポイントを直接打つと
.notdef にフォールスルーする。

| | yMin / yMax | span |
|---|---|---|
| Before (Noto そのまま) | -1047 / +1807 | 2.85×em |
| After (final 2048 UPM) | 約 -660 / +2269 | ~1.43×em (Inter 相当) |

### 設計方針 — UI フォントとして横組み専用

本フォントは **UI・本文用途の横書き専用** として設計する。

- **縦組み・伝統的な日本語組版は非対応。**
- em-square 厳密準拠 (Hiragino 式 hhea = 880 / -120) は追求しない —
  `metricsSource: "sub"` で Inter の比率 (~1.21×em) を継承しているため、
  ベトナム語・ダイアクリティカル付き Latin (~1.11×em) が切り詰めで欠ける。
- トレードオフは受け入れる: head bbox を削って Illustrator のフレーム
  自動サイズを改善する。縦組みイテレーションマーク 〱〲 はこのフォントで
  描画されないが、UI 用途では使わない、という判断。

## Webfont サブセット化 (`webfont/build.py`)

`font.build` の TTF をそのまま Web に乗せるには大きすぎる (1 ウェイト
あたり約 5 MB)。`webfont.build` は各ウェイトを Unicode の範囲で
スライスし、各スライスに対して `unicode-range:` 付き `@font-face` を 1 つ
出す。ブラウザはページのテキストが参照したチャンクだけをダウンロードする。
ここも `unicode-range` というユーザー向けコードポイント方針なので cmap
起点で計画し、各 WOFF2 内で必要な alternate / positioning data は
`fontTools.subset` の layout closure に任せる。
この layout closure により final font の GSUB `ss09` と GPOS `halt` / `vhal` は
該当 subset に保持され、出荷 webfont でも Chromium の `text-spacing-trim` が
両 writing mode で有効になる。`chws` と `vchw` は引き続き存在しない。
サブセット WOFF2 の生成は `--jobs` に従う (デフォルトは CPU 数。Makefile も
`WEBFONT_JOBS` として CPU 数を渡す)。fontTools の subset は pure Python のため
スレッドでは GIL で直列化される。`jobs > 1` ではタスクを round-robin で分割し、
素の子インタプリタ (`python -m webfont.build --subset-worker <tasks.json>`、
`src/parallel.py` 経由) で実行する。macOS/pyenv で webfont 全体の大量タスク投入時に
デッドロックした `ProcessPoolExecutor` の spawn 経路 (issue #33) は使わない。

### ストラテジー

- **`google-japanese`** *(デフォルト)* — Google Fonts の日本語スライス
  方式 (`vendor/nam-files/slices/japanese_default.txt`) を再現。Google
  ホスティングの Noto と同じチャンク境界を使うので、カバレッジとキャッシュ
  挙動が既存の日本語サイトと整合する。
- **`gen`** — 手動設計のプラン: Latin / kana / 句読点 / JIS 16-92 区 /
  残余漢字を `extra_han_slices` で均等分割。

### 出力

```
dist/webfont/gen-interface-jp/
  all.css                # 全ウェイト × 両ファミリー
  400.css                # normal Regular (ウェイトごとに 1 ファイル)
  display-400.css        # display Regular (ウェイトごとに 1 ファイル)
  ...
  w/{family}/{weight}/{slice}.woff2
  nam/{slice}.nam        # 人間可読のコードポイント一覧
  manifest.json          # スライスごとのサイズ / brotli サイズ
```

この段階の CSS は意図的に相対 `./w/...` の WOFF2 URL を使う。
`release.build` は npm install 後やセルフホスト向けに通常の `.css` を残し、
同時に WOFF2 URL をバージョン固定の jsDelivr 絶対 URL へ書き換えた
`cdn/*.css` を出す:

```
dist/release/npm/
  all.css
  cdn/all.css
  400.css
  cdn/400.css
  display-400.css
  cdn/display-400.css
  README.md              # CDN と self-host の使い分けを説明
```

`benchmark.mjs` (Node) はローカルサブセットに対する throttled fetch を
再生し、スライス分割が単一フル WOFF2 比でペイするかを検証する。
比較対象のフル WOFF2 は Regular TTF からオンデマンドで生成する
(`webfont.build` の `--all` なしモード経由)。リリース成果物には含めない。

## リリースパッケージング (`release/build.py`)

下流のコンシューマーが 3 種類、出力も 3 種類:

- **GitHub Releases** (`dist/release/github/`) —
  `GenInterfaceJP-<version>.zip` 1 本に TTF 全 16 本 (両ファミリー × 8
  ウェイト) を同梱。アセット名にバージョンが埋め込まれているので、より
  新しいリリースが「latest」になった後でも各リリースを一意にリンクできる。
  フル WOFF2 単一ファイルは意図的に再配布しない — Web 配信は下記 npm
  サブセット経由が本道、自前ホスティングする場合も TTF→WOFF2 変換は
  fontTools / pyftsubset で容易。
- **npm パッケージ** (`dist/release/npm/`) — webfont サブセット +
  自動生成された `package.json` (name, version, files, OFL-1.1 license) と
  `README.md`。通常の `all.css` / ウェイト別 CSS は npm install 後や
  セルフホスト向けに相対 WOFF2 URL を使う。`cdn/*.css` は jsDelivr
  直読み用に、バージョン固定の絶対 WOFF2 URL を使う。
- **GitHub Pages ミラー** (`dist/release/webfonts/gen-interface-jp/`) —
  webfont CSS / WOFF2 レイアウトの静的ミラーを、デモサイトの隣で配信。

バージョンは `pyproject.toml` (CI では `GITHUB_REF_NAME`) から読む。
font build も同じ共有 metadata helper で `pyproject.toml` を読み、final TTF の
version record を刻印するため、フォント本体とリリース成果物の version source
は分岐しない。github / npm / webfonts ディレクトリの隣にある `manifest.json` には
リリース URL が記録され、下流ツールが参照できる。

## サイト (`site/`)

`site/` 配下の Vite 静的サイト。実行時に jsDelivr の npm CDN 経由で公開
済み webfont パッケージをロードする — つまりライブサイトはサードパーティ
コンシューマーが使うのと同じ npm 成果物を使い、エンドツーエンドでパッケージ
の動作確認になる。サイトは jsDelivr へ直接リンクするため `cdn/*.css` を使う。
GitHub Pages のデプロイは `.github/workflows/pages.yml`
で実行。

`site/index.html` には `https://gen.typesetting.jp/` の Google Search Console
所有権確認用メタタグを含む。URL 検査と再インデックス申請を引き続き利用できる
よう、確認後も公開 HTML に残す。

## テスト

`tests/test_variable.py` では F2DOT14 丸め後の各インスタンスとマスター間の双線形補間を検証する。

```bash
PYTHONPATH=src python3 -m pytest        # 全テスト (~10 秒)
```

テストは表面ごとに `tests/` 直下に分割:

- **`tests/conftest.py`** — 共有フィクスチャ: 実 palt / vpal / vhal / vert / cmap データ
  が必要なテスト用に Noto Variable のサブセットをセッション単位でキャッシュ;
  全グリフ走査が必要な mutation テスト用には `FontBuilder` で組み立てた
  最小 TrueType (Noto 17000 グリフを毎回触るのは無駄)。
- **`tests/test_font_build.py`** — CLI build selection / 共有 bake と
  family 別 intermediate path、和文 vertical body scaling、UPM 設計値換算、project-version metadata
  forwarding
  (`SOURCE_UPM = 1000`, `TARGET_UPM = 2048`)、`_glyph_codepoint`, `_reverse_cmap`,
  `_is_kana_or_punct`, `_is_kana_or_punct_codepoint`,
  `_is_cjk_codepoint`, `_get_vert_alternates`, `_strip_extreme_glyphs`,
  `_add_default_ignorable_glyphs`,
  `_apply_tracking`, `_apply_vertical_tracking`, `_apply_glyph_spacing`, `_glyphs_for_codepoints`,
  `_split_cmap_codepoint_glyph`、明示的な palt/ss09 spacing 方針、
  baseline vhal と縦方向 ss09/vhal retarget、final TTF integrity validation、
  Thin / ExtraBold 用の InterVariable edge instance source 選択 (edge instance は
  module 単位で 1 回だけ生成して共有)。
- **`src/font/verify_edge_instances.py`** — Thin / ExtraBold のビルド後検証。
  生成された InterVariable static instance が vendor static と同じ cmap /
  GSUB / GPOS 表面を保ち、variation table を残さず、指定 `wght` / `opsz`
  座標になっていること、さらに final TTF の metadata が public weight
  100 / 800 のままで InterVariable axis 名を漏らさないことを確認する。
  legacy name ID 1/2 は `<Family> <Weight>` / `Regular`、ID 16/17 が
  family / weight を持つ前提で検証する。
- **`tests/test_proportional.py`** — `_read_palt`,
  `_shift_glyph_x`, `_remove_prop_features`, `make_proportional` (palt
  ベイク、ss09 約物向け reduced palt の base 焼き込み、palt なしグリフの
  メトリクス維持、palt_override の優先、CFF 拒否、feature 削除後の LangSys index 整合性)、
  さらに `ss09` 生成と HarfBuzz shaping。
- **`tests/test_release.py`** — 公開配布の契約: GitHub アセット URL の形
  (サイトのダウンロードボタンが参照)、npm パッケージのレイアウト
  (`files` glob、生成 README、`cdn/*.css` エントリポイント、`license`
  メタデータ、CSS エントリポイントの root 配置)。
- **`tests/test_webfont_build.py`** — コードポイント範囲のマージ、
  unicode-range のフォーマット (5 桁含む)、JIS 区 → コードポイント、
  サブセット計画の配置 / 非重複 / 完全カバレッジ、Google-Japanese
  ストラテジーパーサーのエッジケース (コメント内 `}` を含む)。

| ファイル | テスト数 | 検証内容 |
|---|---|---|
| `test_font_build.py` | 113 | CLI build selection / 共有 bake と family 別 intermediate path、和文 vertical body scaling/tracking、UPM 換算ポリシー、project-version metadata forwarding、グリフ名パース、reverse-cmap kana / 句読点分類、CJK 分類、GSUB/GPOS 走査、baseline palt/vhal 方針、bbox 除去、default-ignorable zero-width glyph 追加、tracking、ss09/halt/vhal feature の retarget、final TTF integrity validation、final runtime feature scaling、InterVariable edge instance 互換性 |
| `test_proportional.py` | 30 | palt 抽出、SinglePos lookup の加算読み取り、グリフ平行移動、vkrn を含む GPOS feature 削除、reduced palt の base 焼き込み、ss09 生成 + 縦方向 no-op を含む shaping |
| `test_parallel.py` | 12 | 子インタプリタ runner: 親への SIGTERM、子の起動中・後始末中のシグナルでも全ての子 (SIGTERM を無視する子を含む) を停止・回収、子の失敗時は例外を送出し残りの子を停止、遅延した SIGINT/SIGTERM がブロック終了時に再送出される (ブロック内の例外より優先) こと、復元中にシグナルが (直接または別スレッド経由で) 届いてもハンドラが復元されること、設定が中断されたら元に戻すこと、他スレッドと状態を共有しないこと |
| `test_release.py` | 2 | GitHub アセット URL 契約、npm パッケージレイアウト (files glob、license、README、self-host/CDN CSS root 配置) |
| `test_webfont_build.py` | 42 | 範囲マージ / 重複除去、5 桁 hex 含む unicode-range、JIS 区マッピング、サブセット計画の配置 / 非重複 / 完全カバレッジ、ストラテジーパーサーのエッジケース |

## コマンド

| コマンド | 用途 |
|---|---|
| `make font` | `FONT_JOBS ?= 8` (ウェイトごとに 1 job) で全ファミリー × 全ウェイトの TTF を生成 |
| `make verify-edge-instances` | Thin / ExtraBold をビルドし、InterVariable edge instance と final TTF metadata を検証 |
| `make webfont` | unicode-range サブセットを生成 (`font` 依存) |
| `make release` | GitHub zip + npm + Pages パッケージ生成 (`webfont` 依存) |
| `make webfont-benchmark` | スライス方式の throttled fetch ベンチ (normal Regular のみビルド) |
| `make npm-pack` | npm パッケージのドライラン検査 |
| `make npm-publish` | npm に publish |
| `make site` | デモサイトのビルド (`site/dist/` がそのまま GitHub Pages artifact) |
| `make serve` | サイトのローカル Vite 開発サーバー |
| `make clean` | `dist/` と `site/dist/` を削除 |
| `python3 -m font.build --jobs 8 [family] [weight ...]` | 全 matrix または部分ビルドを並列実行 (例: `normal Regular`) |
| `python3 -m font.verify_edge_instances` | ビルド済み Thin / ExtraBold edge output を検証 |
| `python3 -m pytest` | テスト実行 |

CI: `.github/workflows/pages.yml` は pull request と `main` への push の
たびに Python テストとデモサイトのビルドを実行し、`main` への push (または
手動実行) のときだけ artifact をアップロードして GitHub Pages にデプロイする。リリースパッケージングはローカル実行に統一 —
詳細は `src/release/README.md` の `make release` + `gh release upload`
の手順を参照。

## 依存

### Python

- `ofl-font-baker` (>= 0.4.11) — コンポジットフォントマージエンジン。
  `metadataMode` で base / sub の identity を継承する。Stage 1 (bake) と
  Stage 3 (merge) を駆動。0.4.0 で `subFont.excludeCodepoints` と
  glyph-name collision rename が追加され、merge 段で日本語慣習記号を
  Noto に残すために利用している。0.4.1 で rename / duplicate された
  グリフに対して縦書き metrics (`vmtx` / `VORG`) と `vert` / `vrt2` GSUB
  マッピングを base から継承するように修正され、上書き対象の縦書き
  位置が崩れない。0.4.5 で `output.upm` が追加され、Noto bake と final merge
  の両段で 2048 UPM の Inter グリッドを維持するために使っている。0.4.6 で
  `output.upm` 適用時の layout table もスケールされるため、この pipeline が
  読むプロポーショナル / 縦書き位置データも active build grid 上に揃う。
  0.4.7 で空の optional name record を出力しないようになり、空の designer /
  designer URL metadata による macOS Font Book の警告を避けられる。
- `fonttools` (>= 4.67.0) — フォントパース、instancer、subsetter、
  GPOS / GSUB の編集。
- `brotli` (>= 1.2.1) — WOFF2 圧縮の明示的な依存。
- `pytest` (>= 9.1.1) — テストランナー。
- `uharfbuzz` (>= 0.57.0) — shaping テストを skip せず実行するための開発依存。

0.4.11 は性能改善リリース: merge 後のフォントを 1 回だけ保存し
(hb.repack の kern フォールバック判定は GPOS のみをコンパイルして確認)、
Latin lookup の重複 deep copy を省き、glyph order の二乗オーダーのループを
解消した。0.4.11 でビルドした TTF 16 個と WOFF2 サブセット 2048 個は
0.4.10 のビルドとテーブル単位で同一で、`make font` は約 58 秒から約 45 秒に短縮した。
0.4.10 は修正済みの Brotli 1.2.1 以降を必須とする。フォント生成コードは 0.4.9 と同一。
0.4.9 ではパッケージ出力先の安全性検査と、一時ディレクトリで生成後に置き換え・失敗時に復元する処理が追加され、既存の出力を保護する。

### Node.js (サイトのみ)

- `vite` — ビルドツール / 開発サーバー。
- サイトは webfont のソースには依存しない — jsDelivr 経由で公開済み npm
  パッケージを読み込む。

### 再現可能な開発環境

開発・CI のランタイムは Python 3.15.1 (`.python-version`) と
Node.js 24.22.1 LTS (`.node-version`)。Python の最低要件は 3.11。
uv 0.13.5 で `uv sync --frozen --extra dev` を実行し、`uv.lock` に固定した
ビルド・テスト依存をインストールする。`make` は `.venv/bin/python` があれば
優先する。Python コマンドを直接実行する場合はこの環境を activate する。
`.venv-node/bin` にプロジェクト用 Node があれば `make` でも優先する。
ユーザーのシェルやシステムの Node は変更しない。
サイトは指定 Node バージョンで `site/` 内から `npm ci` を実行する。
typescript-eslint 8.72.0 が TypeScript <6.1 を要求するため、TypeScript は
6.0.3 を使用する。HarfBuzz.js 1.6.4 は公開 ESM API を利用し、生成する
composition shape データは 0.10.3 と同一。CI も同じバージョンファイルと
Python/npm の固定依存を使う。

依存更新時は同じソースを新旧環境でビルドし、TTF / WOFF2 の全ツリーを
`python scripts/compare_fonts.py BEFORE AFTER --output report.json` で比較する。
展開後の全 SFNT テーブルを検査し、除外するのは `head.created`、
`head.modified`、`head.checkSumAdjustment` のみ。ファイル全体のバイト一致は
別に記録する。テーブルに差があれば TTX データを比較し、GSUB/GPOS の
同等な Extension lookup を展開する。物理的な配置やオフセットだけの差は
`encoding_only` に記録する。フォントの追加・欠落や意味的な差があれば失敗とし、
内容を調査する。差分だけで見た目の退行とは判断しない。

### 2026年10月の依存更新検証

比較基準は GitHub Releases の公開済み **v0.8.0** アセット
`GenInterfaceJP-0.8.0.zip` (SHA-256:
`7619cbc173941d0620d9f8c851c268c20f49237f3411369945e0aec50f222eb2`)。
再生成した全16 TTF の輪郭、メトリクス、cmap、name、組版ルールは一致した。
生成日時・checksum adjustment を除く差は `BASE` のみ。
fontTools 4.64.0 の BASE インスタンス化対応 (#4137) により、Noto の選択
ウェイトで BASE 座標が確定し、variation store が除去される。
Regular の横書き `icfb` は -137→-166、`icft` は1694→1722 (UPM 2048)。
`ideo` と `romn` は変わらない。バイト同一ではなくメタデータに実際の差があり、
BASE による文字揃えを使うアプリでは挙動が変わる可能性がある。
HarfBuzz の全16フォント・512条件 (全 cmap、和欧文サンプル、横/縦方向、
ss09/halt/vhal) の shaping 結果は一致した。
既存の edge-instance 検証には legacy name の古い期待値がある。
ID 1/2 に typographic family/weight を期待しているが、公開版・再生成版とも
style-linking 用の名称 (例: `Gen Interface JP Thin` / `Regular`) を持ち、
family/weight は ID 16/17 に入る。この8件の name 検証失敗は環境更新前から
存在し、今回の退行ではない。

## このドキュメントの保守

以下のいずれかに変更が入った場合、本ファイル (および `ARCHITECTURE.md`) を
更新する:

- ビルドパイプラインの形 (ステージ境界、出力ファイル、中間生成物)
- プロポーショナル化 / トラッキング / bbox 除去の方針
- Webfont サブセット化のストラテジーや出力レイアウト
- リリースパッケージング表面 (zip 名、npm パッケージ形、manifest フィールド)
- テスト基盤 (フィクスチャ、ファイル分割)
- vendor 依存や CI ワークフロー

ドキュメントとコードを同期させるのは変更のフォローアップではなく、
変更そのものの一部とする。
