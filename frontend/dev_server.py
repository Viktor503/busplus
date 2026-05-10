from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
import os
from pathlib import Path


class SpaHandler(SimpleHTTPRequestHandler):
    def do_GET(self):
        base = Path(__file__).resolve().parent
        req = self.path.split("?", 1)[0]

        # Asset request: serve normally if file exists.
        candidate = (base / req.lstrip("/")).resolve()
        try:
            candidate.relative_to(base)
        except ValueError:
            self.send_error(403)
            return

        if req != "/" and candidate.exists() and candidate.is_file():
            return super().do_GET()

        # SPA fallback for routes like /10 or /10,12
        self.path = "/index.html"
        return super().do_GET()


if __name__ == "__main__":
    os.chdir(Path(__file__).resolve().parent)
    server = ThreadingHTTPServer(("127.0.0.1", 5173), SpaHandler)
    print("Frontend dev server running at http://127.0.0.1:5173")
    server.serve_forever()
