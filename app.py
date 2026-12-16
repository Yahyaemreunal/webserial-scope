"""WebSerial Scope başlatıcı."""

from __future__ import annotations

import argparse
import threading
import webbrowser

from webserial_scope.server import create_server


def main() -> None:
    parser = argparse.ArgumentParser(description="WebSerial Scope sunucusu")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8132)
    parser.add_argument("--no-browser", action="store_true")
    args = parser.parse_args()

    server = create_server(args.host, args.port)
    url = f"http://{args.host}:{args.port}/"
    print(f"WebSerial Scope calisiyor: {url}")

    if not args.no_browser:
        threading.Timer(0.6, lambda: webbrowser.open(url)).start()

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
