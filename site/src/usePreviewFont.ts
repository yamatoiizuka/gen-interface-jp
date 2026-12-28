import { useEffect, useRef, useState } from "react";
import { VF_FAMILY } from "./variable";

type Face = { family: string; weight: number };

// Pass the actual text so the browser fetches only matching unicode ranges.
// Type Tester has a different weight and editable string in every row.
async function loadPreview(root: HTMLDivElement, face: Face) {
  if (!document.fonts) return;
  const fields = Array.from(root.querySelectorAll("textarea"));
  const runs = fields.length
    ? fields.map((el) => ({ weight: el.style.fontWeight, text: el.value }))
    : [{ weight: face.weight, text: root.textContent ?? "" }];

  await Promise.all(
    runs.map(async ({ weight, text }) => {
      if (!text) return;
      const fonts = await document.fonts.load(`${weight} 16px "${face.family}"`, text);
      // An edited row can contain only unsupported characters (e.g. emoji).
      if (!fonts.length && !root.querySelector("textarea, [contenteditable]")) {
        throw new Error(`No matching font for ${face.family}`);
      }
    }),
  );
}

export function usePreviewFont(family: string, weight = 400) {
  const ref = useRef<HTMLDivElement>(null);
  // Every variable position uses the same subset files.
  const fileWeight = family === VF_FAMILY ? 400 : weight;
  const [shown, setShown] = useState<Face>({ family, weight: fileWeight });

  useEffect(() => {
    const root = ref.current;
    if (!root || (shown.family === family && shown.weight === fileWeight)) return;
    let current = true;
    const next = { family, weight: fileWeight };
    loadPreview(root, next).then(
      () => { if (current) setShown(next); },
      (error) => { if (current) console.warn("Keeping previous preview font", error); },
    );
    return () => { current = false; };
  }, [family, fileWeight, shown]);

  function warm(nextFamily: string, nextWeight = weight) {
    if (ref.current) {
      void loadPreview(ref.current, { family: nextFamily, weight: nextWeight })
        .catch(() => {}); // Selection retries speculative requests.
    }
  }

  return { ref, shown, warm };
}
