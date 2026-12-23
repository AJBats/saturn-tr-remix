"""Serves the model viewer's folder to this machine alone, so the page keeps
the user's diet choices on disk as they make them: the page posts them to
/choices, written to model_view_choices.json beside it, where Claude reads
them; the page reads them back from there when it opens. Everything else is
served as files.

usage: python tools/model_view_serve.py [folder, build/geo] [port, 8765]
then open http://localhost:8765/model_view.html
"""
import functools
import http.server
import json
import os
import sys

CHOICES = "model_view_choices.json"


class Handler(http.server.SimpleHTTPRequestHandler):
    def choices_path(self):
        return os.path.join(self.directory, CHOICES)

    def do_GET(self):
        if self.path.split("?")[0] != "/choices":
            return super().do_GET()
        if not os.path.exists(self.choices_path()):
            return self.send_error(404)
        data = open(self.choices_path(), "rb").read()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def do_POST(self):
        if self.path.split("?")[0] != "/choices":
            return self.send_error(404)
        body = self.rfile.read(int(self.headers.get("Content-Length", 0)))
        try:
            choices = json.loads(body)
        except ValueError:
            return self.send_error(400)
        temp = self.choices_path() + ".new"
        with open(temp, "w", encoding="utf-8") as f:
            json.dump(choices, f, indent=1)
        os.replace(temp, self.choices_path())
        self.send_response(204)
        self.end_headers()

    def log_message(self, *args):
        pass


def main():
    folder = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else "build/geo")
    port = int(sys.argv[2]) if len(sys.argv) > 2 else 8765
    server = http.server.ThreadingHTTPServer(("127.0.0.1", port), functools.partial(Handler, directory=folder))
    print(f"http://localhost:{port}/model_view.html (choices in {os.path.join(folder, CHOICES)})", flush=True)
    server.serve_forever()


if __name__ == "__main__":
    main()
