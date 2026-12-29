import { createServer } from "node:http";
import { handleRequest } from "./src/node.js";

const host = process.env.HOST || "127.0.0.1";
const port = Number(process.env.PORT || 8787);

createServer(async (req, res) => {
  if (!["GET", "HEAD", "OPTIONS"].includes(req.method)) {
    res.writeHead(405, { Allow: "GET, HEAD, OPTIONS" }).end();
    return;
  }
  try {
    const request = new Request(`http://localhost${req.url}`, { method: req.method });
    const response = await handleRequest(request);
    const body = new Uint8Array(await response.arrayBuffer());
    res.writeHead(response.status, Object.fromEntries(response.headers));
    res.end(body);
  } catch {
    res.writeHead(500).end();
  }
}).listen(port, host, function () {
  console.log(`Subset API listening at http://${host}:${this.address().port}`);
});
