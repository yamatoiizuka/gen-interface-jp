import { readFile } from "node:fs/promises";
import { buffer } from "node:stream/consumers";
import { parseArgs } from "node:util";
import { check } from "./coverage.mjs";

function* strings(value, path = "$") {
  if (typeof value === "string") {
    yield [path, value];
  } else if (value !== null && typeof value === "object") {
    for (const [key, item] of Object.entries(value)) {
      const index = Array.isArray(value) ? key : JSON.stringify(key);
      yield* strings(item, path + "[" + index + "]");
    }
  }
}

function report(location, text) {
  const { missing } = check(text);
  if (!missing.length) return false;
  const labels = missing.map(ch => {
    const code = ch.codePointAt(0).toString(16).toUpperCase().padStart(4, "0");
    return JSON.stringify(ch) + " (U+" + code + ")";
  });
  console.error(location + ": missing " + labels.join(", "));
  return true;
}

async function readText(path) {
  const data = path === "-" ? await buffer(process.stdin) : await readFile(path);
  return new TextDecoder("utf-8", { fatal: true }).decode(data);
}

export async function runCheck(args, command = "gen-interface-jp check") {
  const usage = `Usage: ${command} [--format json|text] FILE...
       ${command} --input FILE
       ${command} --text TEXT

Check UTF-8 files locally. .json files use string values only, including nested
objects and arrays. Other files and - (stdin) are plain text by default.
Exit codes: 0 covered, 1 missing characters, 2 invalid input.`;
  try {
    const { values, positionals: paths } = parseArgs({
      args, allowPositionals: true,
      options: {
        help: { type: "boolean", short: "h" },
        format: { type: "string" },
        text: { type: "string" },
        input: { type: "string", multiple: true },
      },
    });
    if (values.help) {
      console.log(usage);
      return 0;
    }
    paths.push(...(values.input ?? []));
    if (values.text !== undefined) {
      if (paths.length || values.format !== undefined) throw new Error(usage);
      return report("--text", values.text) ? 1 : 0;
    }
    const { format } = values;
    if (!paths.length || ![undefined, "json", "text"].includes(format) ||
        paths.filter(p => p === "-").length > 1) throw new Error(usage);

    let invalid = false;
    let missing = false;
    for (const path of paths) {
      try {
        const text = await readText(path);
        const json = format ? format === "json" : /\.json$/i.test(path);
        const entries = json ? strings(JSON.parse(text)) : text.split(/\r\n?|\n/).entries();
        for (const [key, value] of entries) {
          const location = path + ":" + (json ? key : key + 1);
          if (report(location, value)) missing = true;
        }
      } catch (error) {
        console.error(path + ": " + error.message);
        invalid = true;
      }
    }
    return invalid ? 2 : missing ? 1 : 0;
  } catch (error) {
    console.error(error.message);
    return 2;
  }
}
