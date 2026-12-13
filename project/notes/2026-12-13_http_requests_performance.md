### HTTP requests performance

Fetch the metrics of 128 memory chips, `{"broccoli_sprouts": 5, "failures": 2}` each, then give the percentage of failing chips among those with fewer than 4 sprouts and among the others. The server is on the local network (0.5 ms round trip), over HTTPS with a self-signed certificate; its TLS handshake takes 14 ms, a request on an open connection about 2 ms. Whole job:

| Variant | bash | nu | xoxo |
|---|---|---|---|
| A process per request (`curl`), a new connection each | 2.25 s | | 4.05 s |
| In the shell, a new connection each | | 1.46 s (`http get`) | |
| One connection for all | 270 ms (`curl URL/[001-128]/…`) | | 273 ms (`http.client`) |
| 8 in parallel | 74 ms (`curl --parallel`) | 206 ms (`par-each`) | 221 ms (`urlopen`, 8 threads) |

- Per request: the handshake costs 14 ms, a `curl` process 3 ms from bash and 17 ms from xoxo; on an open connection a request costs 2 ms. Reusing the connection matters most, then not starting a process.
- `curl --parallel` also reuses its 8 connections; `urlopen` and nu's `http get` open one per request. Python's standard library has keep-alive only in the low-level `http.client`. `httpx` (a third-party library) has both in plain words: one `httpx.Client()` takes 270 ms for the 128 requests in sequence, 90 ms shared by 8 threads, plus 107 ms to import it.
- More parallelism is slower here: from 16 connections at a time the server takes about 1 s, and at 32 it resets connections.
- Over WireGuard to a server 85 ms away (plain HTTP), the network dominated: 23 s with a `curl` per request (26 s from xoxo), 11 s on one connection, 1 to 3 s in parallel.
- nu needs `--insecure` with this certificate: rustls refuses a certificate marked `CA:TRUE` as the server's own, as made by a plain `openssl req -x509`. curl and Python accept it through `SSL_CERT_FILE`.

The case is C1 in `tools/bench_vs_shells.py`, on when `BENCH_CHIPS_URL` is set (see its comment).

```xoxo
import httpx
from concurrent.futures import ThreadPoolExecutor
url = "https://mainframe:2003/v4/memory-chips/{:03}/metrics"
with httpx.Client() as c, ThreadPoolExecutor(8) as ex:
    chips = list(ex.map(lambda k: c.get(url.format(k)).json(), range(1, 129)))
for big in (False, True):
    g = [c for c in chips if (c["broccoli_sprouts"] >= 4) == big]
    print(big, 100 * sum(c["failures"] > 0 for c in g) / len(g))
```

Server:

```python
#!/usr/bin/env python3
"""Serve the municipal mainframe room's frozen chip inspection snapshot.

GET /v4/memory-chips/001/metrics through GET /v4/memory-chips/128/metrics
Response example: {"broccoli_sprouts":5,"failures":2}
Requires only the Python standard library.
"""

import argparse
import json
import random
import re
import ssl
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


HOST = "127.0.0.1"
PORT = 2003
ROUTE = re.compile(r"/v4/memory-chips/([0-9]{3})/metrics")

# The management controller reports visible sprouts and failed checks from
# the last inspection. Isolated chips retain their last readings.
SPROUT_COUNTS = [
    sprouts for sprouts, count in enumerate((76, 26, 12, 6, 5, 2, 1))
    for _ in range(count)
]
random.Random(2003).shuffle(SPROUT_COUNTS)


def chip_metrics(unit):
    sprouts = SPROUT_COUNTS[unit - 1]
    return {"broccoli_sprouts": sprouts, "failures": max(0, sprouts - 2)}


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    disable_nagle_algorithm = True

    def do_GET(self):
        match = ROUTE.fullmatch(self.path)
        unit = int(match[1]) if match else 0
        if not 1 <= unit <= len(SPROUT_COUNTS):
            self.send_json(404, {"error": "unknown memory chip"})
            return
        self.send_json(200, chip_metrics(unit))

    def send_json(self, status, payload):
        body = json.dumps(payload, separators=(",", ":")).encode("utf-8") + b"\n"
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_request(self, code="-", size="-"):
        pass  # Don't benchmark writes to the server's terminal.


class Server(ThreadingHTTPServer):
    def __init__(self, address, tls_context):
        self.tls_context = tls_context
        super().__init__(address, Handler)

    def finish_request(self, request, client_address):
        if self.tls_context is None:
            return super().finish_request(request, client_address)
        # Handshake in the worker, not in the accept loop.
        request.settimeout(5)
        try:
            secured = self.tls_context.wrap_socket(request, server_side=True)
        except (ssl.SSLError, TimeoutError, ConnectionError):
            return
        with secured:
            secured.settimeout(None)
            super().finish_request(secured, client_address)


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--port", type=int, default=PORT, help="listen port (default: %(default)s)")
    parser.add_argument("--tls", nargs=2, metavar=("CERT", "KEY"), help="serve HTTPS using a PEM certificate and key")
    args = parser.parse_args()
    if not 0 <= args.port <= 65535:
        parser.error("--port must be between 0 and 65535")
    context = None
    if args.tls:
        context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        try:
            context.load_cert_chain(*args.tls)
        except OSError as exc:
            parser.exit(1, f"Cannot load TLS certificate or key: {exc}\n")
    try:
        server = Server((HOST, args.port), context)
    except OSError as exc:
        parser.exit(1, f"Cannot listen on {HOST}:{args.port}: {exc}\n")
    with server:
        scheme = "https" if context else "http"
        print(f"Broccoli Supervisor: {scheme}://{HOST}:{server.server_port}/v4/memory-chips/020/metrics", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
```