import { useEffect, useState, useSyncExternalStore } from "react";
import { HAS_VARIABLE } from "../config";
import { SectionHead } from "./SectionHead";
import { Slider } from "./Slider";
import { DEFAULT_AXES, variableStyle, type Axes } from "../variable";
import { VariableControls } from "./VariableControls";

type TesterRow = { weight: number; label: string; en: string; jp: string };

// Split into separate en/jp halves so the mobile layout can break between
// them — desktop joins with a space, mobile joins with a newline.
const ROWS: TesterRow[] = [
  { weight: 100, label: "Thin", en: "Gyroscope", jp: "ジャイロスコープ" },
  { weight: 200, label: "ExtraLight", en: "Central Gate", jp: "中央改札" },
  { weight: 300, label: "Light", en: "Driving Range", jp: "航続可能距離" },
  { weight: 400, label: "Regular", en: "Depth 123m", jp: "水深 123m" },
  { weight: 500, label: "Medium", en: "Breakfast Included", jp: "朝食付き" },
  {
    weight: 600,
    label: "SemiBold",
    en: "Cruise Control",
    jp: "オートクルーズ",
  },
  { weight: 700, label: "Bold", en: "Thermography", jp: "サーモグラフィー" },
  {
    weight: 800,
    label: "ExtraBold",
    en: "Tokyo Clear 27℃",
    jp: "東京 晴れ 27℃",
  },
];

const MOBILE_QUERY = "(max-width: 48.75rem)";

function useMediaQuery(query: string): boolean {
  return useSyncExternalStore(
    (onStoreChange) => {
      if (typeof window === "undefined") return () => {};
      const mq = window.matchMedia(query);
      mq.addEventListener("change", onStoreChange);
      return () => mq.removeEventListener("change", onStoreChange);
    },
    () => (typeof window === "undefined" ? false : window.matchMedia(query).matches),
    () => false,
  );
}

const FAMILY_NORMAL = "'Gen Interface JP', sans-serif";
const FAMILY_DISPLAY = "'Gen Interface JP Display', sans-serif";

const SIZE_MIN = 16;
const SIZE_MAX = 128;
const SIZE_DEFAULT = 48;

type TesterRowsProps = {
  activeStyle: "normal" | "display" | "variable";
  axes: Axes;
  size: number;
  sep: string;
};

function TesterRows({ activeStyle, axes, size, sep }: TesterRowsProps) {
  const [values, setValues] = useState<Record<string, string>>({});

  const [sample, setSample] = useState({ ja: "東京 晴れ 27℃", en: "Tokyo Clear 27℃" });
  const fontSize = `${size / 16}rem`;

  if (activeStyle === "variable") {
    return (
      <div className="tester__rows tester__grid" style={{ fontSize }}>
        <link rel="stylesheet" href="./variable/vf.css" />
        {(["ja", "en"] as const).map((lang) => (
          <textarea
            key={lang}
            lang={lang}
            className="tester__row-phrase is-active"
            aria-label={lang === "ja" ? "Variable 日本語" : "Variable English"}
            value={sample[lang]}
            spellCheck={false}
            autoComplete="off"
            rows={1}
            onChange={(event) => setSample({ ...sample, [lang]: event.target.value })}
            style={variableStyle(axes)}
          />
        ))}
      </div>
    );
  }

  const updateValue = (label: string, value: string) => {
    setValues((prev) => ({ ...prev, [label]: value }));
  };

  return (
    <div className="tester__rows" style={{ fontSize }}>
      {ROWS.map(({ weight, label, en, jp }) => {
        const value = values[label] ?? `${en}${sep}${jp}`;

        return (
          <div key={label} className="tester__row">
            <div className="tester__row-head">
              <hr className="tester__row-rule" />
              <span className="tester__row-label">{label}</span>
            </div>
            <div className="tester__phrase-stack">
              {(
                [
                  ["normal", FAMILY_NORMAL],
                  ["display", FAMILY_DISPLAY],
                ] as const
              ).map(([familyKey, fontFamily]) => {
                const active = activeStyle === familyKey;

                return (
                  <textarea
                    key={familyKey}
                    aria-label={`${familyKey} ${label}`}
                    className={`tester__row-phrase${active ? " is-active" : ""}`}
                    value={value}
                    spellCheck={false}
                    autoComplete="off"
                    rows={1}
                    readOnly={!active}
                    tabIndex={active ? 0 : -1}
                    aria-hidden={!active}
                    onChange={(event) => updateValue(label, event.target.value)}
                    style={{ fontFamily, fontWeight: weight }}
                  />
                );
              })}
            </div>
          </div>
        );
      })}
      <hr className="tester__row-rule" />
    </div>
  );
}

export function TypeTester() {
  const [style, setStyle] = useState<TesterRowsProps["activeStyle"]>(() =>
    HAS_VARIABLE && location.hash === "#variable" ? "variable" : "normal",
  );

  useEffect(() => {
    if (HAS_VARIABLE && location.hash === "#variable") {
      document.getElementById("variable")?.scrollIntoView();
    }
  }, []);
  const [axes, setAxes] = useState(DEFAULT_AXES);
  const [size, setSize] = useState(SIZE_DEFAULT);
  const isMobile = useMediaQuery(MOBILE_QUERY);
  const sep = isMobile ? "\n" : " ";

  return (
    <section className="tester" id={HAS_VARIABLE ? "variable" : undefined}>
      <SectionHead name="Type Tester" />

      <div className="tester__body">
        <div className="controls">
          {style !== "variable" && <hr className="controls__rule" />}

          <div className="radio-group">
            {(["normal", "display", "variable"] as const).map((key) =>
              (key !== "variable" || HAS_VARIABLE) && (
                <button
                  key={key}
                  type="button"
                  className={`radio${style === key ? " radio--active" : ""}`}
                  aria-pressed={style === key}
                  onClick={() => setStyle(key)}
                >
                  <span className="radio__circle" />
                  {key[0].toUpperCase() + key.slice(1)}
                </button>
              ),
            )}
          </div>

          <Slider
            kind="size"
            value={size}
            min={SIZE_MIN}
            max={SIZE_MAX}
            onChange={setSize}
            label={`${size}px`}
            /* Reserve pill width for the widest 3-digit value so the track
               stays put as size changes from "16px" to "128px". */
            pillLabels={[`${SIZE_MAX}px`]}
          />
          {style === "variable" && (
            <VariableControls value={axes} onChange={setAxes} />
          )}
        </div>

        <TesterRows
          axes={axes}
          activeStyle={style}
          size={size}
          sep={sep}
        />
      </div>
    </section>
  );
}
