import { createServer } from "node:http";
import { Readable } from "node:stream";
import { handleRequest } from "./src/node.js";

const host = process.env.HOST || "127.0.0.1";
const port = Number(process.env.PORT || 8787);

createServer(async (req, res) => {
  try {
    const init = { method: req.method, headers: req.headers };
    if (req.method === "POST") {
      init.body = Readable.toWeb(req);
      init.duplex = "half";
    }
    const request = new Request(`http://localhost${req.url}`, init);
    const response = await handleRequest(request);
    // A rejected upload may still have unread bytes. Do not reuse this
    // connection for the next request when we stopped reading early.
    if (!req.complete) res.shouldKeepAlive = false;
    const body = new Uint8Array(await response.arrayBuffer());
    res.writeHead(response.status, Object.fromEntries(response.headers));
    res.end(body);
  } catch {
    res.writeHead(400).end();
  }
}).listen(port, host, function () {
  console.log(`Subset API listening at http://${host}:${this.address().port}`);
});
