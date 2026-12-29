#!/usr/bin/env node
import { readFile, writeFile } from "node:fs/promises";
import { parseArgs } from "node:util";
import { subset } from "./client.js";

const help = `Usage: gen-interface-jp check FILE...            Check local translations offline
       gen-interface-jp check --help             Show coverage options
       gen-interface-jp subset [options] --output font.ttf

Subset options

  --origin URL       API server (defaults to SUBSET_ORIGIN)
  --family NAME      normal (default) or display
  --weight NUMBER    100 to 800 by 100 (default 400)
  --text TEXT        Literal text
  --input FILE       UTF-8 text file instead of --text
  --preset NAME      jis1 or jis2 (includes jis1). Both include kana, Latin, digits and symbols.
  --output FILE      Destination TTF

Supply text, a preset, or both. The selection is sent to the configured server.`;

async function main([command, ...args]) {
  if (command === "--help" || command === "-h") return console.log(help);
  if (command === "check") {
    const { runCheck } = await import("./check/cli.mjs");
    process.exitCode = await runCheck(args);
    return;
  }
  if (command !== "subset") throw new Error(help);
  const { values } = parseArgs({
    args,
    options: {
      help: { type: "boolean", short: "h" },
      origin: { type: "string" },
      family: { type: "string" },
      weight: { type: "string" },
      text: { type: "string" },
      input: { type: "string" },
      preset: { type: "string", multiple: true },
      output: { type: "string", short: "o" },
    },
  });
  if (values.help) return console.log(help);
  if (!values.output) throw new Error("Specify --output.");
  if (values.input !== undefined && values.text !== undefined) {
    throw new Error("Use only one of --text and --input.");
  }
  const text = values.input === undefined ? values.text
    : new TextDecoder("utf-8", { fatal: true }).decode(await readFile(values.input));
  if (values.preset?.length > 1) throw new Error("Supply --preset only once.");
  const data = await subset({
    origin: values.origin,
    family: values.family,
    weight: values.weight === undefined ? undefined : Number(values.weight),
    text,
    preset: values.preset?.[0],
  });
  await writeFile(values.output, data);
}

main(process.argv.slice(2)).catch(error => {
  console.error(error.message);
  process.exitCode = 1;
});
