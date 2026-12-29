"""Tests for release packaging — public distribution contracts.

The release pipeline emits artifacts that downstream consumers (jsDelivr,
the demo site, anyone hot-linking GitHub release assets) bind to by URL
or file path. The tests here lock those surfaces down so accidental
renames / restructures fail loudly during CI rather than silently after
publish.

Glue logic that's purely string formatting (e.g. version `v` prefix
stripping) is intentionally left untested — it's trivial enough that a
bug would show up the first time anyone tags a release, and the cost of
the test outweighs the protection.
"""

import argparse
import json
import os
import shutil
import subprocess
from zipfile import ZipFile

import pytest

from release import build as release
from release.build import (
    copy_webfont_package,
    github_asset_urls,
    write_cdn_css_files,
    write_npm_package,
    write_npm_readme,
)


# ---------------------------------------------------------------------------
# GitHub Release assets
# ---------------------------------------------------------------------------

def test_github_asset_urls_are_stable_for_site_downloads():
    """The site's download buttons use this exact URL. Any rename of the zip
    asset or change to GitHub's URL pattern would silently break those
    callers. Pinning the strings here surfaces the break in CI.

    Note: the asset filename embeds the version, and the URL is tag-
    pinned (no `releases/latest/download/...` form). Older site builds
    therefore keep linking at the exact archive they were built
    against, instead of resolving to whatever happens to be latest at
    download time.
    """
    urls = github_asset_urls("owner/repo", "v1.2.3", "1.2.3")
    assert (
        urls["bundle"]
        == "https://github.com/owner/repo/releases/download/v1.2.3/GenInterfaceJP-1.2.3.zip"
    )
    assert urls["checker"] == urls["bundle"].removesuffix(".zip") + "-check.zip"
    # No latestBundle: a versioned filename can't reliably resolve via
    # `latest/download/`, so the surface is intentionally tag-only.
    assert "latestBundle" not in urls


@pytest.fixture
def release_inputs(tmp_path, monkeypatch, synthetic_ttf):
    ttf = tmp_path / "ttf"
    variable = tmp_path / "micro" / "GenInterfaceJP-VF.ttf"
    monkeypatch.setattr(release, "DIST_TTF_PATH", ttf)
    monkeypatch.setattr(release, "VARIABLE_TTF", variable)
    root = "GenInterfaceJP-1.2.3"
    # Keep distinct font bytes so a swapped family or weight breaks the ZIP test.
    variable.parent.mkdir()
    synthetic_ttf.save(variable)
    expected = {
        f"{root}/Gen Interface JP Variable/GenInterfaceJP-Variable.ttf": variable.read_bytes(),
        f"{root}/OFL.txt": release.ofl_text().encode(),
    }
    weights = "Thin ExtraLight Light Regular Medium SemiBold Bold ExtraBold".split()
    for family in ("Gen Interface JP", "Gen Interface JP Display"):
        (ttf / family).mkdir(parents=True)
        for weight in weights:
            filename = f"{family.replace(' ', '')}-{weight}.ttf"
            path = ttf / family / filename
            synthetic_ttf["name"].setName(path.stem, 6, 3, 1, 0x409)
            synthetic_ttf.save(path)
            expected[f"{root}/{family}/{filename}"] = path.read_bytes()

    web = variable.parent / "webfont"
    web.mkdir()
    # Deliberately overlap ranges in non-numeric order to test CSS priority.
    slices = [
        {"index": 119, "unicodeRange": "U+41,U+3001", "codepoints": 2},
        {"index": 3, "unicodeRange": "U+41", "codepoints": 1},
    ]
    (web / "subsets.json").write_text(json.dumps(slices))
    (web / "119.woff2").write_bytes(b"first")
    (web / "003.woff2").write_bytes(b"last")
    (web / "007.woff2").write_bytes(b"stale")

    source = tmp_path / "webfont"
    (source / "w").mkdir(parents=True)
    (source / "nam").mkdir()
    (source / "all.css").write_text('src:url("./w/normal/400/000.woff2")')
    (source / "manifest.json").write_text("{}")
    args = argparse.Namespace(
        version="1.2.3",
        output=tmp_path / "release",
        webfont_source=source,
        repository="owner/repo",
    )
    return args, expected


def test_github_zip_groups_all_three_families_in_separate_folders(release_inputs):
    args, expected = release_inputs
    release.build_release(args)
    archive = args.output / "github" / "GenInterfaceJP-1.2.3.zip"
    with ZipFile(archive) as bundle:
        assert sorted(bundle.namelist()) == sorted(expected)
        for name, contents in expected.items():
            assert bundle.read(name) == contents


def test_github_zip_requires_the_variable_font(release_inputs):
    args, _ = release_inputs
    release.VARIABLE_TTF.unlink()
    with pytest.raises(FileNotFoundError, match="GenInterfaceJP-VF.ttf"):
        release.build_release(args)
    assert not (args.output / "github").exists()


def test_checker_archive_has_exactly_the_npm_coverage_and_no_fonts(release_inputs, synthetic_ttf):
    args, _ = release_inputs
    release.build_release(args)
    root = "GenInterfaceJP-1.2.3-check"
    with ZipFile(args.output / "github" / f"{root}.zip") as bundle:
        files = {
            "coverage.json", "coverage.mjs", "characters.mjs", "presets.mjs", "ttf.mjs", "cli.mjs", "check.mjs"
        }
        assert set(bundle.namelist()) == {f"{root}/{name}" for name in files | {"LICENSE", "OFL.txt"}}
        for name in files:
            assert bundle.read(f"{root}/{name}") == (args.output / "npm/check" / name).read_bytes()
        data = json.loads(bundle.read(f"{root}/coverage.json"))
        assert list(map(ord, data["characters"])) == sorted(synthetic_ttf.getBestCmap())
        assert data["presets"] == {
            "kana": "、あア・", "latin": "A", "jis1": "A─、あア・一", "jis2": "A─、あア・一"
        }


def test_checker_rejects_a_different_repertoire(release_inputs, synthetic_ttf):
    args, _ = release_inputs
    for table in synthetic_ttf["cmap"].tables:
        table.cmap.pop(ord("A"), None)
    synthetic_ttf.save(release.VARIABLE_TTF)
    with pytest.raises(ValueError, match="Inconsistent character coverage"):
        release.build_release(args)


@pytest.mark.skipif(not shutil.which("node"), reason="Node.js required to run the packaged CLI")
def test_offline_translation_check(release_inputs, tmp_path):
    args, _ = release_inputs
    release.build_release(args)
    npm = args.output / "npm"
    root = "GenInterfaceJP-1.2.3-check"
    with ZipFile(args.output / "github" / f"{root}.zip") as bundle:
        bundle.extractall(tmp_path)
    standalone = tmp_path / root / "check.mjs"

    def node(*params, stdin=b""):
        return subprocess.run(
            ["node", *params], cwd=npm, input=stdin, capture_output=True, timeout=10,
            env={**os.environ, "SUBSET_ORIGIN": "invalid"},
        )

    # Keys, non-string leaves, newlines and tabs are not rendered characters.
    (npm / "ok.json").write_text('{"≒":[{"label":"Aあ\\n\\t"}, null, 22, false]}', encoding="utf-8-sig")
    assert b"node check.mjs" in node(standalone, "--help").stdout
    assert node(standalone, "ok.json").returncode == 0
    (npm / "bad.json").write_text(
        json.dumps({"ui": {"temp": ["A", "A≒≒😊"]}}), encoding="utf-8"
    )
    (npm / "ui.txt").write_bytes("あ\r\nA✔\n".encode())
    for command in [(standalone,), ("cli.js", "check")]:
        result = node(*command, "ok.json", "bad.json", "ui.txt")
        assert result.returncode == 1
        assert result.stderr.decode().splitlines() == [
            'bad.json:$["ui"]["temp"][1]: missing "≒" (U+2252), "😊" (U+1F60A)',
            'ui.txt:2: missing "✔" (U+2714)',
        ]
        assert node(*command, "--format", "json", "-", stdin=b'{"x":"A"}').returncode == 0
        assert node(*command, "--text", "A").returncode == 0
        assert node(*command, "--text", "≒").returncode == 1
        for preset, ok, missing in [("kana", "あア・", "A"), ("latin", "A", "あ")]:
            assert node(*command, "--preset", preset, "--text", ok).returncode == 0
            assert node(*command, "--preset", preset, "--text", missing).returncode == 1
        assert node(*command, "--preset", "jis1", "ok*.json").returncode == 0
        assert node(*command, "--preset", "jis2", "--text", "𠮷").returncode == 1
        assert node(*command, "--preset", "jis3", "--text", "A").returncode == 2
        assert node(*command, "--preset", "jis1", "--font", release.VARIABLE_TTF, "ok.json").returncode == 2
        assert node(*command, "--font", release.VARIABLE_TTF, "--text", "あ〰").returncode == 0
        assert node(*command, "--preset", "jis1", "--text", "あ〰").returncode == 1
        assert node(*command, "--font", "ui.txt", "ok.json").returncode == 2
        assert node(*command, "missing*.json").returncode == 2
        assert node(*command, "--text", "\u200b").stderr == b"--text: missing U+200B\n"
        assert node(*command).returncode == 2
        assert node(*command, "missing.json", "bad.json").returncode == 2
        assert node(*command, "-", stdin=b"\xff").returncode == 2
        assert node(*command, "--format", "json", "-", stdin=b"[").returncode == 2

    api = node("--input-type=module", "-e", """
        import { check, subset } from "./index.js";
        import assert from "node:assert/strict";
        assert.equal(typeof subset, "function");
        assert.deepEqual(check("Aあ😊😊≒"), { supported: false, missing: ["😊", "≒"], coverage: 2/5 });
        assert.deepEqual(check("\\r\\n\\t"), { supported: true, missing: [], coverage: 1 });
        assert.deepEqual(check("あA", { preset: "kana" }).missing, ["A"]);
        assert.deepEqual(check("あA", { preset: "latin" }).missing, ["あ"]);
        assert.deepEqual(check("あ〰", { preset: "jis1" }), { supported: false, missing: ["〰"], coverage: 0.5 });
        assert.throws(() => check("亜", { preset: "constructor" }), TypeError);
        assert.throws(() => check(null), TypeError);
    """)
    assert api.returncode == 0, api.stderr.decode()


def test_variable_webfonts_keep_order_and_share_version_pinned_subsets(release_inputs):
    args, _ = release_inputs
    manifest = release.build_release(args)["webfonts"]
    base = "https://cdn.jsdelivr.net/npm/gen-interface-jp@1.2.3/"
    assert (args.output / "npm" / "client.js").is_file()
    assert not (args.output / "webfonts" / "gen-interface-jp" / "client.js").exists()
    for key in ("npm", "static"):
        css_path = args.output / manifest[f"{key}VariableCss"]
        cdn_path = args.output / manifest[f"{key}VariableCdnCss"]
        root = css_path.parent
        assert css_path.name == "variable.css"
        assert cdn_path == root / "cdn/variable.css"
        css = css_path.read_text()
        assert css.count('font-family:"Gen Interface JP Variable"') == 2
        assert css.count("font-weight:100 800;") == 2
        assert css.index('url("./w/variable/119.woff2")') < css.index("unicode-range:U+41,U+3001;")
        assert css.index("unicode-range:U+41,U+3001;") < css.index('url("./w/variable/003.woff2")')
        assert css.endswith("unicode-range:U+41;}")
        assert cdn_path.read_text() == css.replace('url("./', f'url("{base}')
        assert (root / "all.css").read_bytes() == (args.webfont_source / "all.css").read_bytes()
        files = root / "w/variable"
        assert {p.name: p.read_bytes() for p in files.iterdir()} == {
            "119.woff2": b"first", "003.woff2": b"last",
        }
        variable = json.loads((root / "manifest.json").read_text())["variable"]
        assert variable["css"]["path"] == "variable.css"
        assert [s["path"] for s in variable["subsets"]] == ["w/variable/119.woff2", "w/variable/003.woff2"]


def test_variable_webfonts_require_every_listed_subset(release_inputs):
    args, _ = release_inputs
    (release.VARIABLE_TTF.parent / "webfont/003.woff2").unlink()
    with pytest.raises(FileNotFoundError, match="003.woff2"):
        release.build_release(args)


# ---------------------------------------------------------------------------
# npm package layout
# ---------------------------------------------------------------------------

def test_copy_webfont_package_keeps_css_entrypoints_at_package_root(tmp_path):
    """jsDelivr serves the npm package as static files. Consumers reference
    `.../gen-interface-jp/all.css` and per-weight CSS like `400.css` /
    `display-400.css` directly from the package root, with `cdn/*.css`
    variants for direct jsDelivr use. Moving them or renaming them is a
    breaking change in the public CDN URL space.

    This test stages a minimal source tree, runs the same copy + package
    write that `release.build` performs, and asserts the resulting npm
    directory still has CSS entrypoints at the root, the WOFF2 chunks
    under `w/{family}/{weight}/`, and a `package.json` whose `name` /
    `version` / `style` / `files` glob match what jsDelivr and `npm
    publish` rely on.
    """
    source = tmp_path / "source"
    (source / "w" / "normal" / "400").mkdir(parents=True)
    (source / "nam").mkdir()
    (source / "all.css").write_text(
        'src:url("./w/normal/400/000.woff2")',
        encoding="utf-8",
    )
    (source / "400.css").write_text(
        'src:url("./w/normal/400/000.woff2")',
        encoding="utf-8",
    )
    (source / "display-400.css").write_text(
        'src:url("./w/display/400/000.woff2")',
        encoding="utf-8",
    )
    (source / "manifest.json").write_text("{}", encoding="utf-8")
    (source / "nam" / "000.nam").write_text("0x20\n", encoding="utf-8")
    (source / "w" / "normal" / "400" / "000.woff2").write_bytes(b"woff2")

    out_dir = tmp_path / "npm"
    copy_webfont_package(source, out_dir, include_nam=False)
    write_cdn_css_files(out_dir, "1.2.3")
    write_npm_readme(out_dir)
    write_npm_package(out_dir, "1.2.3", "owner/repo", "Aaあ𠮷")

    # Public CSS entrypoints stay at package root.
    assert (out_dir / "all.css").is_file()
    assert (out_dir / "400.css").is_file()
    assert (out_dir / "display-400.css").is_file()
    assert (out_dir / "cdn" / "all.css").is_file()
    assert (out_dir / "cdn" / "400.css").is_file()
    assert (out_dir / "cdn" / "display-400.css").is_file()

    # WOFF2 chunks live under w/{family}/{weight}/ — referenced by
    # `src: url("./w/normal/400/000.woff2")` from the CSS files.
    assert (out_dir / "w" / "normal" / "400" / "000.woff2").is_file()
    assert 'url("./w/normal/400/000.woff2")' in (out_dir / "400.css").read_text(
        encoding="utf-8"
    )
    assert (
        'url("https://cdn.jsdelivr.net/npm/gen-interface-jp@1.2.3/w/normal/400/000.woff2")'
        in (out_dir / "cdn" / "400.css").read_text(encoding="utf-8")
    )
    assert (
        'url("https://cdn.jsdelivr.net/npm/gen-interface-jp@1.2.3/w/display/400/000.woff2")'
        in (out_dir / "cdn" / "display-400.css").read_text(encoding="utf-8")
    )

    package = json.loads((out_dir / "package.json").read_text(encoding="utf-8"))
    assert package["name"] == "gen-interface-jp"
    assert package["version"] == "1.2.3"
    # `style` drives `<link>` resolution when consumers `import`
    # gen-interface-jp without specifying a path.
    assert package["style"] == "all.css"
    assert package["type"] == "module"
    assert package["main"] == "./index.js"
    assert "check" in package["files"]
    assert json.loads((out_dir / "check/coverage.json").read_text())["characters"] == "Aaあ𠮷"
    assert package["types"] == "./client.d.ts"
    assert package["bin"] == {"gen-interface-jp": "./cli.js"}
    assert not package.get("dependencies")
    for name in ("index.js", "client.js", "client.d.ts", "cli.js", "warnings.js", "LICENSE"):
        assert name in package["files"]
        assert (out_dir / name).is_file()
    assert (out_dir / "cli.js").read_text().startswith("#!/usr/bin/env node")
    assert not list(out_dir.rglob("*.ttf"))
    assert not list(out_dir.rglob("*.wasm"))
    # `files` controls what `npm publish` ships. Missing any of these
    # globs would publish an empty / broken package even if the local
    # build directory looked right.
    assert "*.css" in package["files"]
    assert "cdn" in package["files"]
    assert "manifest.json" in package["files"]
    assert "README.md" in package["files"]
    assert "w" in package["files"]
    readme = (out_dir / "README.md").read_text(encoding="utf-8")
    for filename in ("400.css", "display-800.css", "variable.css"):
        assert f'import "gen-interface-jp/{filename}"' in readme
        assert f'href="https://cdn.jsdelivr.net/npm/gen-interface-jp@latest/cdn/{filename}"' in readme
    assert 'import { check } from "gen-interface-jp"' in readme
    assert "npx --offline gen-interface-jp check" in readme
    assert 'import { subset } from "gen-interface-jp"' in readme
    for preset in ("kana", "latin", "jis1", "jis2"):
        assert f'preset: "{preset}"' in readme
    assert "npx gen-interface-jp subset --preset jis1" in readme
    assert "check --font device.ttf" in readme
    assert "check --preset jis1" in readme
    entries = readme.split("## Entry Points", 1)[1].split("\n## ", 1)[0]
    rows = [line for line in entries.splitlines() if line.startswith("| `")]
    assert [row.split("`")[1] for row in rows] == [
        "400.css", "display-400.css", "variable.css", "all.css"
    ]
    assert "`cdn/all.css`" in rows[-1] and "Deprecated" in rows[-1]
    assert "./w/normal/400/000.woff2" in readme
    assert "gen-interface-jp@latest/w/" not in readme
    # OFL.txt rides alongside the package as part of the OFL §2
    # "include this license" requirement for redistribution.
    assert "OFL.txt" in package["files"]
    # `nam/` is build-tooling output (one human-readable codepoint
    # listing per slice) — kept locally for inspection but excluded
    # from the published npm tarball to keep downloads lean.
    assert "nam" not in package["files"]
    assert package["license"] == "(OFL-1.1 AND MIT)"
    assert package["engines"]["node"] == ">=22.17.0"
    assert package["sideEffects"] == ["**/*.css"]
