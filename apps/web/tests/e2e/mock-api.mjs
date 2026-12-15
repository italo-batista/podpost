import { Buffer } from "node:buffer";
import { createServer } from "node:http";

const server = createServer((request, response) => {
  if (request.url === "/health") {
    response.writeHead(200).end("ok");
    return;
  }
  if (
    request.method === "GET" &&
    /^\/api\/v1\/conversions\/[a-zA-Z0-9]+\/audio$/.test(request.url ?? "")
  ) {
    response.writeHead(200, { "content-type": "audio/mpeg" });
    response.end(Buffer.from("ID3fixture"));
    return;
  }
  response.writeHead(404).end();
});

server.listen(8000, "0.0.0.0");
