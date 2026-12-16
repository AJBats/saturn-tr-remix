"""curveserve.py: serves the curve tool's pages (tools/levelcurves.py builds them) on this machine only, and keeps
what each page has set, as it changes, in <dir>/state/<spot>.json and <dir>/state/latest.json for Claude to read:
every control, the curves, the camera, the selected texture and the last surface clicked, the lights.

    python -I tools/curveserve.py <curves dir> [port]
        then open http://127.0.0.1:<port>/levelcurves_<spot>.html (port 8765 by default). Pages opened from the
        disk (file://) work as before but share nothing.
"""
import functools
import http.server
import json
import os
import re
import sys
import urllib.parse

MOST = 4 << 20      # bytes a state may have


class Handler(http.server.SimpleHTTPRequestHandler):
    def do_POST(self):
        url = urllib.parse.urlparse(self.path)
        if url.path != "/state":
            self.send_error(404)
            return
        spot = urllib.parse.parse_qs(url.query).get("spot", [""])[0]
        n = int(self.headers.get("Content-Length", "0"))
        if not re.fullmatch(r"[a-z0-9_]{1,32}", spot) or not 0 < n <= MOST:
            self.send_error(400)
            return
        body = self.rfile.read(n)
        try:
            json.loads(body)
        except ValueError:
            self.send_error(400)
            return
        folder = os.path.join(self.directory, "state")
        os.makedirs(folder, exist_ok=True)
        for name in (spot + ".json", "latest.json"):
            path = os.path.join(folder, name)
            with open(path + ".tmp", "wb") as f:
                f.write(body)
            try:
                os.replace(path + ".tmp", path)
            except PermissionError:     # being read just now: the next change writes it
                pass
        self.send_response(204)
        self.end_headers()

    def end_headers(self):
        self.send_header("Cache-Control", "no-store")      # a rebuilt page, not the browser's old copy
        super().end_headers()

    def log_message(self, *args):
        pass


def main():
    folder = os.path.abspath(sys.argv[1])
    port = int(sys.argv[2]) if len(sys.argv) > 2 else 8765
    server = http.server.ThreadingHTTPServer(("127.0.0.1", port), functools.partial(Handler, directory=folder))
    print(f"curve tool pages at http://127.0.0.1:{port}/ from {folder}; what they set goes to {os.path.join(folder, 'state')}", flush=True)
    server.serve_forever()


if __name__ == "__main__":
    main()
