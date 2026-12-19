import { useEffect, useState } from "react";
import { HAS_VARIABLE } from "../config";
import { variableStyle } from "../variable";
import { SectionHead } from "./SectionHead";
import { VariableControls } from "./VariableControls";
import { Slider } from "./Slider";

const JP =
  "Gen Interface JP は、デジタルインターフェースのために設計された、欧文と和文の調和を目指す書体です。明快な UI 用書体である Inter に、Noto Sans JP の和文グリフを合わせ、多言語環境で一貫した読みやすさを実現します。";

const EN =
  "Gen Interface JP is a typeface designed for digital interfaces that aims to harmonize Latin script with Japanese. Blending Inter with Noto Sans JP, it ensures consistent readability across multiple languages.";

const NORMAL = 14;
const DISPLAY = 32;

const WEIGHT_NAMES: Record<number, string> = {
  100: "Thin",
  200: "ExtraLight",
  300: "Light",
  400: "Regular",
  500: "Medium",
  600: "SemiBold",
  700: "Bold",
  800: "ExtraBold",
};

/** Reading-section size labels: the desktop string ("32px" etc.) is shown
 *  above the breakpoint, the mobile string is shown below it — matches the
 *  CSS overrides on .reading__row-text--{32,21,12} that swap to absolute
 *  px on mobile so the text doesn't shrink with the html font-size scaling. */
function PxLabel({ desktop, mobile }: { desktop: string; mobile: string }) {
  return (
    <span className="reading__row-label">
      <span className="sp-none">{desktop}</span>
      <span className="pc-none">{mobile}</span>
    </span>
  );
}

export function Reading() {
  const [variable, setVariable] = useState(
    () => HAS_VARIABLE && location.hash === "#variable",
  );
  const [weight, setWeight] = useState(400);
  const [opsz, setOpsz] = useState(variable ? 23 : NORMAL);
  // Keep the precise values when toggling back from a static comparison.
  const display = opsz >= (NORMAL + DISPLAY) / 2;
  const shownOpsz = variable ? opsz : display ? DISPLAY : NORMAL;
  const family = display ? "Gen Interface JP Display" : "Gen Interface JP";
  const shownWeight = variable ? weight : Math.round(weight / 100) * 100;

  const sampleStyle = variable
    ? variableStyle({ wght: shownWeight, opsz: shownOpsz })
    : { fontFamily: `"${family}", sans-serif`, fontWeight: shownWeight };

  useEffect(() => {
    if (HAS_VARIABLE && location.hash === "#variable") {
      document.getElementById("variable")?.scrollIntoView();
    }
  }, []);

  // Preload each static family when first selected so dragging
  // the slider doesn't trigger first-time WOFF2 fetches that briefly
  // swap fallback fonts in. The webfont is sliced via unicode-range, so
  // each weight's WOFF2 chunks for these specific characters need to be
  // primed individually — passing the actual text to `document.fonts.load`
  // resolves the unicode-range matching and pulls only the chunks that
  // cover it. We fire and forget; subsequent slider moves consult the
  // now-warm font cache.
  useEffect(() => {
    if (typeof document === "undefined" || !("fonts" in document)) return;
    if (variable) return;
    const text = JP + EN;
    for (const w of Object.keys(WEIGHT_NAMES)) {
      document.fonts.load(`${w} 16px '${family}'`, text);
    }
  }, [family, variable]);

  return (
    <section className="reading" id={HAS_VARIABLE ? "variable" : undefined}>
      <SectionHead name="Reading" />

      <div className="reading__body">
        <div className="controls">
          <hr className="controls__rule" />
          {HAS_VARIABLE && (
            <label className="reading__toggle">
              <input
                type="checkbox"
                checked={variable}
                onChange={(event) => setVariable(event.target.checked)}
              />
              Variable
            </label>
          )}
          {variable ? (
            <VariableControls
              value={{ wght: weight, opsz }}
              onChange={(next) => {
                setWeight(next.wght);
                setOpsz(next.opsz);
              }}
            />
          ) : (
            <>
              <Slider
                kind="weight"
                opsz={shownOpsz}
                value={shownWeight}
                min={100}
                max={800}
                step={100}
                onChange={setWeight}
                label={WEIGHT_NAMES[shownWeight]}
                pillLabels={Object.values(WEIGHT_NAMES)}
              />
              <Slider
                kind="opsz"
                weight={shownWeight}
                value={shownOpsz}
                min={NORMAL}
                max={DISPLAY}
                step={DISPLAY - NORMAL}
                onChange={setOpsz}
                label={display ? "Display" : "Normal"}
                pillLabels={["Normal", "Display"]}
              />
            </>
          )}
        </div>

        <div className="reading__rows">
          <div className="reading__row">
            <hr className="reading__row-rule" />
            <div className="reading__row-inner">
              <PxLabel desktop="32px" mobile="24px" />
              <p style={sampleStyle} className="reading__row-text--32">{JP}</p>
            </div>
          </div>

          <div className="reading__row">
            <hr className="reading__row-rule" />
            <div className="reading__row-inner">
              <PxLabel desktop="32px" mobile="24px" />
              <p style={sampleStyle} className="reading__row-text--32">{EN}</p>
            </div>
          </div>

          <div className="reading__row">
            <hr className="reading__row-rule" />
            <div className="reading__row-cols">
              <div className="reading__col-21">
                <PxLabel desktop="21px" mobile="15px" />
                <p style={sampleStyle} className="reading__row-text--21">{JP}</p>
              </div>
              <div className="reading__col-12">
                <PxLabel desktop="12px" mobile="10px" />
                <p style={sampleStyle} className="reading__row-text--12">{JP}</p>
              </div>
            </div>
          </div>

          <div className="reading__row">
            <hr className="reading__row-rule" />
            <div className="reading__row-cols">
              <div className="reading__col-21">
                <PxLabel desktop="21px" mobile="15px" />
                <p style={sampleStyle} className="reading__row-text--21">{EN}</p>
              </div>
              <div className="reading__col-12">
                <PxLabel desktop="12px" mobile="10px" />
                <p style={sampleStyle} className="reading__row-text--12">{EN}</p>
              </div>
            </div>
          </div>

          {/* Mobile-only: at desktop the 12px sample sits next to the 21px in
              the same row; on narrow viewports it reflows into its own row to
              avoid a long, awkward stretch of body copy at one column width. */}
          <div className="reading__row reading__row--mobile-only">
            <hr className="reading__row-rule" />
            <div className="reading__row-inner">
              <PxLabel desktop="12px" mobile="10px" />
              <p style={sampleStyle} className="reading__row-text--12">{JP}</p>
            </div>
          </div>

          <div className="reading__row reading__row--mobile-only">
            <hr className="reading__row-rule" />
            <div className="reading__row-inner">
              <PxLabel desktop="12px" mobile="10px" />
              <p style={sampleStyle} className="reading__row-text--12">{EN}</p>
            </div>
          </div>

          <hr className="reading__row-rule" />
        </div>
      </div>
    </section>
  );
}
