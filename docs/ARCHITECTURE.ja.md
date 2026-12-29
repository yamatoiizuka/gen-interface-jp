# Gen Interface JP — アーキテクチャ

## 静的版と可変版の生成

`make preview` は静的版16本とデモサイトをローカルで生成する。
静的版と可変版は `font.build` の和文計算を共有し、それぞれ単独で生成できる。

```text
Noto Sans JP Variable
  ├─ font.build + Inter / Inter Display → dist/ttf/
  │    └─ webfont.build → dist/webfont/gen-interface-jp/ → release.build
  └─ font.variable_direct + InterVariable → dist/variable/direct/{work,masters} + GenInterfaceJP-VF.ttf
       └─ font.noto_master → dist/variable/master/NotoJP-adjusted.ttf
            └─ font.variable_inter → dist/variable/two-axis/
                 └─ font.variable_yaku → dist/variable/yaku/
                      └─ font.variable_micro → dist/variable/micro/
                           ├─ GenInterfaceJP-VF.ttf → release.build
                           └─ webfont.variable → micro/webfont/ → release.build
```

### 1. マスター生成と合成

1. `font.variable_direct` は Noto の 100 / 270 / 355 / 465 / 575 / 690 / 800 / 900 で
   下記の加工を行う。InterVariable は
   125 / 200 / 300 / 400 / 500 / 600 / 700 / 775、opsz 14 / 32 で展開する。
   `work/` の加工前後のフォント、16個の合成マスター、互換性を検査した2軸VFを保存する。
2. `font.noto_master` は direct の Thin と ExtraBold から和文の輪郭と縦原点を補間する。
   Display は丸めた Normal を整数移動する。IUP 許容差0、送り幅は8点。
3. `font.build` は各ウェイトで Noto の浮動小数点座標を直接変換し、ファミリーごとに一度丸める。
   静的版の誤差は最大0.5。可変版の両端は Normal で一致し、Display は整数移動で最大1違う。
   可変版は丸めた両端を補間するため、Noto からの字形の最大誤差は0.9826単位。
   中間ウェイトで静的版との輪郭差は最大1。縦原点は本文用グリフで一致し、
   対象外の U+FB01 と U+FB03 では最大2違う。
4. `font.variable_inter` は direct の欧文を残し、和文の輪郭・メトリクス・gvar を
   調整済みマスターのものに差し替える。[軸と補間](#軸と補間)、
   [縦組みの PNWD](#縦組みの-pnwd)、[検証](#検証)を参照。

```
WEIGHTS の各ウェイトに対して:
  → font-baker bake: variable Noto → static TTF
                    (dist/intermediate/NotoSansJP-<Weight>-Inst.ttf)
                    inheritBase で designer/OFL/version を継承
                    familyName を Noto Sans JP に設定し、weight を指定
                    両ファミリーで同じ中間ファイルを再利用する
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
    record を final ss09 用に保持し、Noto 元来の vpal/vkrn 挙動は公開しない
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
    (fontTools reorderGlyphs) し、Noto Variable の元の点列から
    Noto 由来のグリフの輪郭と縦原点を計算する
  → final glyph 名に対して yakumono-only ss09 を生成: 横方向 alternate は
    palt 残差、縦組み form alternate は baseline vhal の全量を使う;
    optional spacing 無効時の縦組みは基本の全角ベタ組を維持
  → 同じ retarget 済み ss09 調整から GPOS halt / vhal を再生成し、Chromium の
    CSS text-spacing-trim を横組み・縦組みの両方で有効化
  → post-merge で U+200C、U+200D、U+FE00-U+FE0F に zero-width の
    default-ignorable 空 glyph を追加し、format 4 / format 12 cmap に載せる。
    Gen Interface JP に解決された絵文字兼用テキスト記号の直後に variation
    selector や ZWJ が来たとき、literal なコンポーザーが tofu 表示するのを防ぐ。
    format 14 UVS は変更しない
  → 保存後に再読込して final TTF の整合性を検証: .notdef が GID 0、
    maxp count、cmap target、composite component、GSUB/GPOS compile
```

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
dist/ttf/ + dist/variable/micro/（TTF と webfont/）+ dist/webfont/gen-interface-jp/ を使用
  → GenInterfaceJP-<version>.zip (可変版1本と静的版16本)
  → webfont package を npm/      にコピー (package.json + README.md 同梱)
  → webfont package を webfonts/ にコピー (Pages 配信用ミラー)
  → バージョン固定の jsDelivr WOFF2 URL を持つ cdn/*.css を追加
  → manifest.json に version, tag, アセット URL を記録
```

## direct マスターの準備 (`font/build.py`)

### Stage 1 — variable から static へベイク

font-baker を Noto Variable に対して base-only で実行。wght 軸はファミリー
ごとのウェイト値に固定 (`Regular = 465`、`SemiBold = 690` のように非整数:
Noto の軸は非線形で、整数位置の太さでは Inter より細く見えるため目視で
合わせ込んだ値)。`output.metadataMode = "inheritBase"` で Noto の
designer / OFL / manufacturer / version を継承する。最終合成時の説明文
（name ID 10）には元のファミリー名（ID 1）が入る。全ウェイトで既定スタイルの
「Thin」が付かないよう、中間ファイルの `output.familyName` を `Noto Sans JP` に指定する。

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
   XPlacement / XAdvance を LSB / advance に加算する。輪郭の横移動は合成後に行う。
   Noto の palt エントリは
   原則として全量で焼き込むが、`PALT_FEATURE_CHARS` の約物は分割する。
   palt 調整量の 34% を `hmtx` に焼き込んでデフォルトでもある程度
   詰まる base metrics にし、残り 66% は final の yakumono-only `ss09`
   stylistic set「約物半角」用に保持する。ss09 の UI 名は Windows Unicode
   name レコードのみ (en 0x409 / ja 0x411、`mac=False`) で書く —
   ofl-font-baker 0.4.8+ の「Mac name レコードを出荷しない」方針に合わせる。Noto の典型的な 1000-UPM source
   scale の `XAdvance=-500` 約物は 2048-UPM では `-1024` 相当になり、
   palt-off で `-348` が base advance に焼かれ、`palt` 有効時に残り
   `-676` が適用される。静的版の縦送りは既定で全角。縦組みの `.ss09` には
   Noto の baseline `vhal` の全調整量を適用する。
   `make_proportional` では `palt`, `vpal`, `halt`, `vhal`,
   `vkrn` を削除するが、final merge 後に `ss09` と同じ横・縦の調整から新しい
   `halt` / `vhal` を生成し、Chromium の CSS `text-spacing-trim` を両方向で
   有効にする。`chws` / `vchw` は PNWD 版と Micro にだけ追加する。`palt` / `vpal` は
   公開し直さない。Adobe のメトリクス詰めは `palt` を持つフォントに必ず適用する
   ため、残差の `palt` があると Illustrator で約物が半角幅に固定され、可変版の
   PNWD 軸が効かなくなる。代償として、ちょうど 1em の約物しか詰めない
   Illustrator の既定の文字組みセットは、0.81em の約物の上にアキを足す
   (約 1.31em)。Illustrator では文字組みを「なし」にするか自作のセットを使う。
   palt なしグリフは自動的に
   sidebearing を詰めない; 後続の明示的な spacing ルールが触らない限り
   元の `hmtx` を維持する。
   `U+30FB` (・) は Noto では `U+2027` (‧) と同じ `uni2027` を共有して
   いるため、palt ベイク前に `uni30FB` として分離する。これにより `‧` と
   `・` は必要に応じて別々の optional spacing record を持てる。source palt と
   baseline vhal record はどちらも新しい `uni30FB` glyph へコピーし、split 後も
   横・縦の optional spacing を維持する。
2. **トラッキング** (`_apply_tracking`, `_apply_vertical_tracking`) — advance を `tracking` 分広げ、
   中間 LSB に `tracking // 2` を加算する。輪郭には元の設計値の半分を使う。
   kana / 句読点はファミリー設定の `trackingKana` で別値。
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
   輪郭には後で換算前の左側の値を使う。各エントリは特定グリフを特定の隣接リズムに
   対して個別チューニングする想定なので、慎重に追加すること。これも
   ユーザー向けコードポイント方針なので、対象 glyph は cmap から解決する。現在の調整値は
   `font/build.py` の `FAMILIES` を参照。小書きひらがな / カタカナは、
   palt 後に詰まり気味に見えるため、このレイヤーで左右に明示的な余白を
   足す。大半の小書き仮名は左右 15 units を基準にしつつ、カタカナの
   小書き「ィ」「ャ」や、ひらがなの小書き「ょ」などは見え方に合わせて
   個別値を持つ。`U+30FB` (・) を含む約物はここでは扱わない: tracking は
   通常どおり通し、palt の 34% は既定で base に焼き込み済みで、残りの詰めを
   `palt` が担う。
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

#### Noto 由来の輪郭を最後に 1 回だけ丸める

Inter 由来のグリフは変えない。Noto 由来のグリフはすべて下記の式で再計算する。
欧文の合字 5 字（U+FB00〜U+FB04、ﬀ ﬁ ﬂ ﬃ ﬄ）も Inter の cmap にないため
Noto 由来で、0.8.1 と比べて輪郭が 2〜3 単位動くことがある。

中間ファイルはレイアウト、送り幅、グリフを空にする判断に使う。
各ウェイトで 1 回、fontTools の `instantiateVariableFont` が対応する Noto の
`wght` で 1000 UPM の輪郭を補間し、`OVERLAP_SIMPLE` を設定する。
両ファミリーでこのインスタンスをメモリ上で共有し、合成後に
`_write_noto_geometry` で丸めるまで小数座標を保つ。横移動量 `s` は
基準 palt の XPlacement（対象の約物は 34%）、適用するトラッキングの半分、
`glyphSpacing` の左側の値を 1000 UPM のまま小数で合計する。
送り幅は従来どおり 2048 UPM の整数で計算する。

```text
x' = round(0.925 × (2.048 × (x + s)))
y' = round(0.925 × 2.048 × y + 51)
```

最終 LSB は xMin に揃え、空のグリフでは 0 とする。合成時に cmap から
外れて名前が変わるスロットも元のグリフ ID で対応付ける。U+30FB の分割と
`.orig` への改名には元の Noto の点列を使う。`ss09` は完成した輪郭を複製し、
従来どおり最終単位の整数で調整する。

Noto の縦原点 `O` は全ウェイトで一定。和文の縦書き本文では
`round(0.925 × 2.048 × O + 51)` とする。縦トラッキングは送り幅にだけ加え、
従来の倍率を適用する。本文以外では、補間した元の yMax から求めた
`2.048 × (O − yMax)` を変換後の輪郭上端（空なら 0）に足してから丸める。
これで元の上サイドベアリングを光学縮小せずに保てる。縦原点から最終 yMax を
引いた値を TSB に記録する。Inter の輪郭とメトリクスは、Noto の縦書き本文の
メトリクスを使う U+2025 も含め、従来の合成方針を維持する。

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
`text-spacing-trim` を両方の writing mode で有効にする。

Chromium は字形の外接矩形と送りから約物を分類する。PNWD 軸の途中で判定が
切り替わると詰め量が急変するため、軸を追加する段階で PNWD 版と Micro にだけ
`chws` / `vchw` を入れる。ChainContextPos が隣の字に応じて詰める字を選び、
送りに合わせて変化する `halt` / `vhal` の lookup を使う。U+2329 / U+232A と
縦書き用互換文字を含む組が詰まるのも、この 2 版だけ。静的版と two-axis 版は
Chromium の自動の詰めに任せる。静的版の分割 Web フォントで文脈規則を使うと、
別ファイルに分かれた約物の組で詰めが外れる。

Micro は入力と前後の文脈の Coverage から、縦字形の置換元を含めて符号位置を
逆引きし、和文の最後のスライスにまとめる。欧文引用符などは英字との
カーニングを保つため、従来どおり後続の欧文範囲を優先する。

## プロポーショナルメトリクス (`font/proportional.py`)

CJK フォントは全角がデフォルト: 全グリフがアウトライン幅に関係なく同じ
em-square を占有し、`palt` GPOS が runtime に kana / Latin を光学的に
詰める。`palt` を有効にしないアプリ (Adobe の和文コンポーザー、ブラウザ
フォールバック、CJK を等幅扱いするレイアウトエンジン) では live の調整が
効かない。Gen Interface JP では多くの palt を `hmtx` に焼き込み、optional
約物にも reduced palt 分を base に焼くことで、palt 無効時も完全な等幅
フォールバックにならないようにする。

`make_proportional` は `PALT_FEATURE_CHARS` の48字に
`RUNTIME_PALT_BASE_SCALE = 0.34` を使う。合成後の `palt` は残差だけを適用し、
焼き込み済みのかなや欧文には二重に適用しない。
最終的な輪郭の書き出しには TrueType の `glyf` が必要になる。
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

縦の `vhal` と `ss09` はともに字の本体1894の半分947を引き、字間は残す。
送り1911、1894、2048に対して残りはそれぞれ964、947、1101。

`_remove_prop_features` は GPOS を 2 段で歩く: FeatureRecord の削除と、
それに対応する LangSys インデックスの再マップ。レコード削除は後ろの全
レコードのインデックスを動かすので、各 LangSys の `FeatureIndex` 配列を
生き残ったレコードに対して再キーする必要がある。feature 削除後は、どの
生存 feature からも参照されない lookup だけを pruning する; 共有 lookup は
残す。横方向の `kern` は GPOS に残し、`vkrn` は削除するため、静的版の既定の
縦組みは基本ボディグリッド上で組まれる。互換用の GSUB では、
`_install_ss09_punctuation_feature` が従来の palt 残差から横方向 `.ss09` metric
alternate を作り、baseline `vhal` から縦組み form の `vmtx` delta を持つ
alternate を作って、UI 名「約物半角」の `ss09` stylistic set を生成する。
既存の横方向 PairPos kerning は `.ss09` alternate にも拡張するため、substitution
後も `kern` は効き続ける。横・縦の調整後、`ss09` の元 glyph と複製だけを対象に、
それぞれの `USE_MY_METRICS` を調べる。部品と複合 glyph の横送り、
横原点（xMin − 左サイドベアリング）、縦送り、縦原点（yMax ＋ 上サイドベアリング）のいずれかが違えば、継承フラグを外す。
輪郭と元のメトリクス表は変えず、元 glyph と複製が自身の値を使えるようにする。
横方向 alternate は元 glyph の `vmtx` record をコピーし、
縦組み form alternate は vhal の advance / placement 全量を適用する。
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

cmap の分割後、基底のかなと濁点・半濁点 (U+3099 / U+309A) の組を、GSUB の
`ccmp` 合字規則 (24 組) と cmap の符号位置を NFD で 2 字に分解した結果
(58 組) から集める。結合文字と、存在する場合は合成済みの字を、基底の
スライスの CSS `unicode-range` と WOFF2 の両方に加える。元のスライスにも残す。
合成字形のない組（む゙・モ゙、ㇰ〜ㇿ＋濁点など）は対象外とする。

HarfBuzz は GSUB の前に正規合成することがある。Chromium では、合成済みの字を
基底の WOFF2 だけに加えた段階では 5 組が合成されなかった。基底の CSS 範囲にも
U+3094 と U+30F7〜U+30FA を加えると、5 組とも合成された。これらの字を直接
入力した場合は、どちらのスライスでも横組み・縦組みともにグリフ・送り・位置が
一致する。

全体のフォントは Inter の GDEF の分類を引き継ぐが、濁点・半濁点は未分類のまま。
053・061・119 に分類済みのグリフがないと、fontTools は GDEF の
`GlyphClassDef` を削除する。すると HarfBuzz が濁点・半濁点をマークと推定し、
単独で縦組みしたときの送りをゼロにして字間調整分が失われる。
このため WOFF2 内に U+0301（分類 3）を残し、CSS の範囲には加えない。

各 WOFF2 内の layout closure は `fontTools.subset` に任せる。
この layout closure により final font の GSUB `ss09` と GPOS `halt` / `vhal` は
該当 subset に保持され、出荷 webfont でも Chromium の `text-spacing-trim` が
両 writing mode で有効になる。静的版には `chws` / `vchw` がなく、
約物の詰めは Chromium の自動処理に任せる。
サブセット WOFF2 の生成は `--jobs` に従う (デフォルトは CPU 数。Makefile も
`WEBFONT_JOBS` の既定値は6)。fontTools の subset は pure Python のため
スレッドでは GIL で直列化される。`jobs > 1` ではタスクを round-robin で分割し、
素の子インタプリタ (`python -m webfont.build --subset-worker <tasks.json>`、
`src/parallel.py` 経由) で実行する。macOS/pyenv で webfont 全体の大量タスク投入時に
デッドロックした `ProcessPoolExecutor` の spawn 経路 (issue #33) は使わない。

### ストラテジー

- **`google-japanese`** *(デフォルト)* — Google Fonts の日本語スライス
  方式 (`vendor/nam-files/slices/japanese_default.txt`) に従い、最初の分割には
  Google が配信する Noto と同じチャンク境界を使う。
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
  variable.css
  cdn/variable.css
  w/variable/000.woff2 ... 131.woff2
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
  `GenInterfaceJP-<version>.zip` の展開先直下に3つのファミリーフォルダと `OFL.txt` を配置する。
  `Gen Interface JP/` と `Gen Interface JP Display/` には各8ウェイトの TTF を、
  `Gen Interface JP Variable/` には3軸の `GenInterfaceJP-Variable.ttf` を収録する。
  別配布の `GenInterfaceJP-<version>-check.zip` は全17ファイルに共通する
  Unicode cmap とオフライン検査用の Node.js スクリプトを収録する。
  収録範囲が一致しないときはリリースビルドを停止する。
  アセット名にバージョンが埋め込まれているので、より
  新しいリリースが「latest」になった後でも各リリースを一意にリンクできる。
  フル WOFF2 単一ファイルは意図的に再配布しない — Web 配信は下記 npm
  サブセット経由が本道、自前ホスティングする場合も TTF→WOFF2 変換は
  fontTools / pyftsubset で容易。
- **npm パッケージ** (`dist/release/npm/`) — webfont サブセット +
  自動生成された `package.json` (name, version, files, OFL-1.1 AND MIT) と
  `README.md`。通常の `all.css` / ウェイト別 CSS は npm install 後や
  セルフホスト向けに相対 WOFF2 URL を使う。`cdn/*.css` は jsDelivr
  直読み用に、バージョン固定の絶対 WOFF2 URL を使う。
  パッケージのルートから `check` と `subset` を型定義付きで公開する。
  `check` はCLIとJSのどちらでも全収録文字またはプリセットを対象にローカルで実行できる。
  CLIの `--font` は端末用TTFのUnicode cmap（形式4または12）を直接読む。
  `subset` は指定したAPIに接続し、元のTTF、Wasm、生成用の依存関係はサーバーに配置する。
- **Webfont ミラー** (`dist/release/webfonts/gen-interface-jp/`) —
  セルフホスト用に CSS と WOFF2 の構成をローカルに複製する。
  Pages のワークフローがアップロードするのは `site/dist/` のみ。

バージョンは `pyproject.toml` (CI では `GITHUB_REF_NAME`) から読む。
font build も同じ共有 metadata helper で `pyproject.toml` を読み、final TTF の
version record を刻印するため、フォント本体とリリース成果物の version source
は分岐しない。github / npm / webfonts ディレクトリの隣にある `manifest.json` には
リリース URL が記録され、下流ツールが参照できる。

## 可変フォント

### 生成と配信

リポジトリ直下で `uv sync --frozen --extra dev` を実行する。`make variable` は
`dist/variable/` 以下の3版にそれぞれ `GenInterfaceJP-VF.ttf` と `.woff2` を生成する。
`make variable-webfont` は `micro/webfont/` にプレビュー用の `vf.css`、分割版132本、
適用順と文字範囲を記録した `subsets.json` を生成する。
既存の Micro から分割版と CSS だけを再生成するには
`PYTHONPATH=src .venv/bin/python -m webfont.variable --jobs 6` を実行する。

v0.9.0 のローカル実測値（バイト）。最終行は分割版132本の合計で、
配布用の `variable.css`（105,823バイト、gzip レベル9で30,873バイト）は別。
圧縮後のサイズはビルドごとに変わり得る。

| ディレクトリ | TTF | WOFF2 |
| --- | ---: | ---: |
| two-axis | 13,401,492 | 5,648,140 |
| yaku (PNWD) | 13,572,652 | 5,654,720 |
| micro | 13,756,840 | 5,682,756 |
| micro/webfont | — | 8,893,524 |

`make release` はこの順序で `variable.css` と `cdn/variable.css` を生成する。
両方とも `w/variable/` の同じ分割ファイルを参照し、ブラウザが必要な分だけ取得する。
プレビューの `vf.css` は従来の `Gen Interface JP VF` を使い、配布用の CSS は
TTF と同じ `Gen Interface JP Variable` を使う。npm パッケージの `manifest.json` の
`variable` に可変版の情報をまとめ、`all.css` と従来の集計値は静的版に限定する。

```css
@import "./variable.css";

body {
  font-family: "Gen Interface JP Variable", sans-serif;
  font-weight: 400;
  font-optical-sizing: none;
  font-variation-settings: "opsz" 14, "PNWD" 83;
}
```

### 軸と補間

| 軸 | 範囲 | 既定値 |
| --- | --- | ---: |
| `wght` | 100–800 | 100（Thin） |
| `opsz` | 2軸版・PNWD 版は14–32、Micro は8–32 | 14 |
| `PNWD` | PNWD 版・Micro は50–100 | 83 |

OpenType では、`halt`（Alternate Half Widths）のように、1字ごとの送りを Width と呼ぶ。
縦方向の寸法を表す独自軸には `YOPQ` や `YTLC` など Y で始まるタグが多いため、
この軸には Punctuation Width を略した `PNWD` を使う。
どの軸も表示名を英語と日本語で持つ（Weight / 太さ、Optical size / オプティカルサイズ、
Punctuation Width / 約物幅）。軸名を言語別に出すアプリ（Illustrator など）では、
UI の言語に合う方が表示される。

2048 UPM で、ファイルの既定は Thin。STAT では Regular（400）を標準とする。
`fvar` では既定の Thin に name ID 17、Regular に256以上の専用IDを使う。
従来のサブファミリー名と STAT の省略時の名称には ID 2 を引き続き使う。
名前付き8ウェイトの `avar` は、HarfBuzz が `fvar` だけで正規化した値を入力、
Noto の正規化後の値を出力とする。direct の欧文も gvar、HVAR、VVAR、GDEF（GPOS）、
BASE の頂点をこの8点にそろえる。範囲外のウェイトは和欧とも両端に固定する。
和文の輪郭と上下の仮想点は Noto の Thin から Black へのウェイト差分1本で表す。
上の仮想点は `yMax + tsb`、下はそこから縦送りを引いた位置に置く。

横の PNWD は HVAR と gvar の左右の仮想点で42字を調整する。83では光学サイズごとの
字間を保ち、50と100では光学サイズによらずそれぞれ0.5em、1em に固定する。
「〒＃＄＆＊￥」は Gen の字間を維持する。Micro は14未満で和文の横の字間だけを広げ、
8で字間の分類に応じて27または40単位を加える。欧文は14のまま。

軸で調整する場合は追加の詰めを無効にする。`palt` / `vpal` は意図的に持たせない。
Adobe のメトリクス詰めは `palt` があれば必ず適用するため、半角幅に固定されて
PNWD が効かなくなる。明示的に半角にする場合は `ss09` を使う。節点の間では座標の量子化や送りと GPOS の別々の丸めで
1単位の差が生じることがある。

### 縦組みの PNWD

静的版は既定で全角。可変版の PNWD と Micro は、最終 `vhal` の対象と
`vert` 置換先の計44字で字の本体 B だけを伸縮する。送りは
`B × PNWD / 100 + T`。B は1894、縦の字間 T は opsz 8・14 で17、32で0。
50 / 83 / 100 の送りは Normal と Micro で964 / 1589 / 1911、
Display で947 / 1572 / 1894。U+2027 など全角2048の5字も同じ947を
上限に詰め、1101 / 1726 / 2048 になる。

静的版の `vhal` の送り調整と上移動にそれぞれ `(100 − PNWD) / 50` を掛ける。
開きは上、閉じ・句読点は下、中央は両側を詰める。既定83では横と同じ
係数0.34と丸め関数を使い、送りを322減らし、上移動を順に322、0、161とする。
既定値を `vmtx` に入れ、GPOS `vert` は PNWD の負側と正側で差分を補間する。
縦の字間は元の `vmtx` と VVAR に残る。VVAR と gvar の上下仮想点には
PNWD の変形を加えない。`vhal` は静的版との差だけを詰める。Chromium の
`text-spacing-trim` が選んだ字も同じ。`ss09` は静的版と同じ調整済みの
置換先を使う。

縦の対象は静的版の `vhal` に従う。横だけに効くのは「！？；＂＇＾｀」の7字。
縦だけに効くのは U+2027、U+2329/U+232A、U+FF5C と U+FE10〜FE48 の対象縦字形。
`vert` を切った素の「・」の縦送りは opsz 14 で PNWD によらず1589。

PNWD 版と Micro の `vhal` は GPOS `vert` 適用後の残りを詰めるため、単独では既定83以外で半角にならない。
両者は GDEF の負側・正側の PNWD 領域を共有するが、丸めは別々に行う。
66.5 では HarfBuzz の送り・縦位置が静的版の `vhal` と最大1単位違う。
たとえば 400/14 の「（」の送りは964に対して965になる。

横の PNWD 対象で縦字形のない8字は `vert` と `vrt2` で固定幅の複製に置換する。
左右の仮想点の差分を平均し、縦組みの列の中心にそろえる。

### ブラウザの制約

macOS の Playwright WebKit 27.2 では Micro の縦組みは83%固定で、明示した
`vhal` も効かなかった。Safari でも同様に行頭の詰めを含めて効かない前提で使う
（実機 Safari は未測定）。CSS では `chws` / `vchw` を明示せず、
ブラウザの自動指定に任せる。横組みで `halt` と `chws`、縦組みで `vhal` と `vchw` を
同時に明示すると、約物が二重に詰まることがある。
縦組みで対象字をすべて詰めるには `vhal` を明示する。横組みの `vhal` は保証外。

macOS の Chromium は既定の縦送りと上余白を使うため、Thin 以外では輪郭の yMax の
変化分だけ縦原点がずれ、Display でも既定の字間が残ることがある。正立の欧文は既定の
横送りで中央を決めるため横にもずれる。厳密な縦位置が必要なら静的版を使う。

### Micro の分割

`webfont.variable` は Google Fonts の日本語120範囲と欧文等4範囲の順序・重複を保ち、
残りを8分割する。`chws` / `vchw` のルールが参照する字（入力と文脈）を
最後の日本語スライスにまとめ、約物の文脈がフォントの切り替えで途切れないようにする。
後の規則が優先される。Chromium は字形処理中も cmap 参照を制限するため、
かな82組（ccmp 24、正規合成58）は基底の分割先の WOFF2 と `unicode-range` の両方に
濁点・半濁点と符号化済みの合成字を入れる。053・061・119に計7件を追加する。
結合文字のある分割先では GDEF のマーク分類を保つ。分割先をまたぐ合成やカーニングは保証できない。

### 検証

静的版と可変版をローカルで生成して比較する。最後の2コマンドには macOS と Swift が必要。

```sh
make font
make variable-webfont
export PYTHONPATH=src
.venv/bin/python scripts/verify_vertical.py
.venv/bin/python scripts/verify_subsets.py
.venv/bin/python scripts/verify_inter_masters.py
.venv/bin/python scripts/verify_coretext.py
.venv/bin/python scripts/verify_coretext.py --micro
```

## 動的なTTFサブセット

`make worker-assets` は `worker/prepare.py` で `dist/ttf/` の静的版の
バージョン、ウェイト、共通の収録文字を確認し、TTF、配布用のOFL、
文字一覧を `dist/worker/` に書き出す。さらに `jis1` の範囲に絞った小型版を各書体の
`_titles/` 配下に用意する。npm、Webフォント分割、Pagesから独立している。

`worker/src/service.js` はオフライン検査と共通の処理で入力と元フォントの収録範囲を照合し、
入力とNFC合成後の文字のうち、収録されている文字を保持する。
`kana` はかな、`latin` はラテン文字を対象に、それぞれ数字・空白・句読点を含める。
`jis1` は両者に記号とJIS第1水準の漢字を、`jis2` はさらに第2水準の漢字を加える。
`src/release/coverage.py` はWebフォントと共通のJIS区点変換で検査用と生成用のプリセットを作る。
指定したプリセットに `text` の文字を追加できる。
Node版はローカルファイルを読み、Workers版はASSETS経由で読み込む。
Workers版はバージョン、書体、プリセット名と、プリセット外の収録文字をソートしたものをキーにGETの結果をキャッシュする。
未収録文字のヘッダーはキャッシュの読み書き後にリクエストごとに付ける。
長文のPOSTはキャッシュしない。事前生成版が有効で、プリセットに追加する収録文字がなければ、
ASSETSからTTFを直接配信する。
重複を除いて256字以内で全文字が小型版にあれば `_titles/` を、それ以外では `_fonts/` を使う。
メモリ上のキャッシュは同じ書体の小型版と全収録版をパスで区別する。
共通のHarfBuzz Wasm処理は起動時に小さな見本フォントを処理して初期化する。
実行環境ごとに直近4書体を保持し、入れ替え時にメモリを解放する。
準備後の `worker/` で `npm test` を実行すると両環境と組版結果を検証できる。
セットアップと計測手順は[APIガイド](../worker/README.ja.md)を参照。

## デモサイト

`make serve` と `make site` はどちらも Vite が `pyproject.toml` からバージョンを取得する。
`site/index.html` はそのバージョンの静的版 (`cdn/all.css`) と
Gen Interface JP Variable (`cdn/variable.css`) を jsDelivr から読み込む。
ローカルでのフォント生成は不要。

Web Fonts と Reading では Normal、Display、Variable を個別に選べる。
静的版のウェイトは8段階で、opsz は Normal が 14、Display が 32、PNWD は 83 に固定する。
Variable では wght 100〜800、opsz 8〜32、PNWD 50〜100 を調整できる。
Web Fonts は選択に応じて CDN のリンクと CSS の例を更新する。
`/#variable` を開くと Reading は Variable で始まる。

`site/index.html` には `https://gen.typesetting.jp/` の Google Search Console
所有権確認用メタタグを含む。URL 検査と再インデックス申請を引き続き利用できる
よう、確認後も公開 HTML に残す。

## テスト

`tests/test_variable.py` では F2DOT14 丸め後の各インスタンスとマスター間の双線形補間を検証する。

```bash
PYTHONPATH=src python3 -m pytest        # 全テスト
```

テストは表面ごとに `tests/` 直下に分割:

- **`tests/conftest.py`** — 共有フィクスチャ: 実 palt / vpal / vhal / vert / cmap データ
  が必要なテスト用に Noto Variable のサブセットをセッション単位でキャッシュ;
  全グリフ走査が必要な mutation テスト用には `FontBuilder` で組み立てた
  最小 TrueType (Noto 17000 グリフを毎回触るのは無駄)。
- **`tests/test_font_build.py`** — CLI build selection / 共有 bake と
  和文 vertical body scaling、UPM 設計値換算、project-version metadata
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
- **`scripts/verify_static_rounding.py`** は静的版全体について、小数の横移動を含む各点の誤差、
  縦原点、テーブル差分、HarfBuzz の位置を検査し、main の dd28a38 (#44, baker 0.4.12) でビルドした TTF と比較する。
  実行手順は [font の README](../src/font/README.md) を参照。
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
  初期分割とカバレッジ、濁点・半濁点の重複と WOFF2 のレイアウト保持、Google-Japanese
  ストラテジーパーサーのエッジケース (コメント内 `}` を含む)。

可変版のテストは全8ウェイトの direct との一致、軸端、halt、縦組み、サブセットの範囲・カーニングを検査する。
旧静的版との比較だけは `dist-baseline/ttf-0.8.1/` を必要とする。

| ファイル | テスト数 | 検証内容 |
|---|---|---|
| `test_font_build.py` | 119 | CLI build selection / 共有 bake と family 別 intermediate path、和文 vertical body scaling/tracking、UPM 換算ポリシー、project-version metadata forwarding、グリフ名パース、reverse-cmap kana / 句読点分類、CJK 分類、GSUB/GPOS 走査、baseline palt/vhal 方針、bbox 除去、default-ignorable zero-width glyph 追加、tracking、ss09/halt/vhal feature の retarget、final TTF integrity validation、final runtime feature scaling、InterVariable edge instance 互換性 |
| `test_proportional.py` | 33 | palt 抽出、SinglePos lookup の加算読み取り、グリフ平行移動、vkrn を含む GPOS feature 削除、reduced palt の base 焼き込み、ss09 生成 + 縦方向 no-op を含む shaping |
| `test_parallel.py` | 12 | 子インタプリタ runner: 親への SIGTERM、子の起動中・後始末中のシグナルでも全ての子 (SIGTERM を無視する子を含む) を停止・回収、子の失敗時は例外を送出し残りの子を停止、遅延した SIGINT/SIGTERM がブロック終了時に再送出される (ブロック内の例外より優先) こと、復元中にシグナルが (直接または別スレッド経由で) 届いてもハンドラが復元されること、設定が中断されたら元に戻すこと、他スレッドと状態を共有しないこと |
| `test_release.py` | 9 | 収録文字検査とCLI、GitHub アセット URL と ZIP の構成、npm の配布内容、可変版の分割順、欠落検出、CDN とセルフホストの参照先 |
| `test_webfont_build.py` | 43 | 範囲マージ / 重複除去、5 桁 hex 含む unicode-range、JIS 区マッピング、初期分割とカバレッジ、濁点・半濁点の重複と WOFF2 のレイアウト保持、ストラテジーパーサーのエッジケース |

## コマンド

| コマンド | 目的 |
|---|---|
| `make masters` | direct と調整済み和文を生成 |
| `make variable` | 共通マスターから Micro まで生成 |
| `make variable-webfont` | 可変サブセットと CSS を生成 |
| `make preview` | 静的版16本とサイトを生成 |
| `make font` | `FONT_JOBS ?= 4` (ウェイトごとに 1 job) で全ファミリー × 全ウェイトの TTF を生成 |
| `make verify-edge-instances` | Thin / ExtraBold をビルドし、InterVariable edge instance と final TTF metadata を検証 |
| `make webfont` | unicode-range サブセットを生成 (`font` 依存) |
| `make release` | GitHub ZIP + npm + Pages パッケージ生成 (`webfont` と `variable-webfont` に依存) |
| `make webfont-benchmark` | スライス方式の throttled fetch ベンチ (normal Regular のみビルド) |
| `make npm-pack` | npm パッケージのドライラン検査 |
| `make npm-publish` | npm に publish |
| `make site` | デモサイトのビルド (`site/dist/` がそのまま GitHub Pages artifact) |
| `make serve` | サイトのローカル Vite 開発サーバー |
| `make clean` | `dist/` と `site/dist/` を削除 |
| `python3 -m font.build --jobs 4 [family] [weight ...]` | 全 matrix または部分ビルドを並列実行 (例: `normal Regular`) |
| `python3 -m font.verify_edge_instances` | ビルド済み Thin / ExtraBold edge output を検証 |
| `python3 -m pytest` | テスト実行 |

`.github/workflows/pages.yml` は pull request と `main` への push の
たびに pytest、サイトの `npm ci`、`npm run lint`、`make site` の順に実行する。
`main` への push (または
手動実行) のときだけ artifact をアップロードして GitHub Pages にデプロイする。リリースパッケージングはローカル実行に統一 —
詳細は `src/release/README.md` の `make release` + `gh release upload`
の手順を参照。

## 依存

### Python

- `ofl-font-baker` (>= 0.4.12) — コンポジットフォントマージエンジン。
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
- `uharfbuzz` (>= 0.57.0) — 可変版の生成とシェーピングテストに使用。

0.4.12 は言語系ごとに同じタグの機能を統合するため、Noto と Inter の
両方の `ccmp` が働く。Inter の GDEF 分類とマーク集合も引き継ぎ、
結合記号の送りや合字処理に使う。コピーした Inter の字には共通の
縦原点を与える。和文の字面縮小とベースライン移動に合わせた
縦メトリクスの調整は引き続き Gen 側で行う。

0.4.11 は性能改善リリース: merge 後のフォントを 1 回だけ保存し
(hb.repack の kern フォールバック判定は GPOS のみをコンパイルして確認)、
Latin lookup の重複 deep copy を省き、glyph order の二乗オーダーのループを
解消した。0.4.11 でビルドした TTF 16 個と WOFF2 サブセット 2048 個は
0.4.10 のビルドとテーブル単位で同一で、`make font` は約 58 秒から約 45 秒に短縮した。
0.4.10 は修正済みの Brotli 1.2.1 以降を必須とする。フォント生成コードは 0.4.9 と同一。
0.4.9 ではパッケージ出力先の安全性検査と、一時ディレクトリで生成後に置き換え・失敗時に復元する処理が追加され、既存の出力を保護する。

### Node.js

- `worker/` は動的サブセットに `harfbuzzjs`、テストとデプロイにWranglerを使う。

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
