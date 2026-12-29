import { copyFile, mkdir, writeFile } from "node:fs/promises";
import { subset } from "./src/node.js";
import { presets } from "./src/presets.js";

const staged = process.argv.includes("--stage");
const root = staged ? "../dist/worker/assets/_presets" : "../dist/worker/presets";
await mkdir(root, { recursive: true });
if (!staged) await copyFile("../dist/worker/assets/OFL.txt", `${root}/OFL.txt`);
for (const family of ["normal", "display"]) {
  for (let weight = 100; weight <= 800; weight += 100) {
    for (const [name, sets] of Object.entries(presets)) {
      const data = await subset({ family, weight, sets });
      const dir = `${root}/${name}/${family}`;
      await mkdir(dir, { recursive: true });
      await writeFile(`${dir}/${weight}.ttf`, data);
      console.log(`${dir}/${weight}.ttf  ${data.length} bytes`);
    }
  }
}
