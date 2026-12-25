import os
from http.server import ThreadingHTTPServer
from backend import H

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 8000))
    print("FRESHLY запущен, порт", port)
    ThreadingHTTPServer(("0.0.0.0", port), H).serve_forever()
