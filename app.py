"""AI Duo CLI. Downloads and account configuration are always explicit."""
import argparse
import os
import sys

from aiduo.browser import validate
from aiduo.core import Problem, Stop, data_root, encode
from aiduo.server import Server, Workspace

SMOKE = {"index.html": '<!doctype html><html lang="en"><head><title>AI Duo check</title>'
         '<meta name="viewport" content="width=device-width"></head><body><main>Browser ready</main></body></html>',
         "styles.css": "", "app.js": ""}


def main():
    parser = argparse.ArgumentParser(description="AI Duo local website workspace")
    parser.add_argument("--port", type=int, default=os.environ.get("PORT", "8000"))
    parser.add_argument("--data-dir", default=data_root())
    parser.add_argument("--private-origin", default=os.environ.get("AIDUO_PRIVATE_ORIGIN"))
    parser.add_argument("--diagnostics", action="store_true")
    args = parser.parse_args()
    if not 0 <= args.port <= 65535:
        parser.error("port must be between 0 and 65535")
    try:
        workspace = Workspace(args.data_dir, os.environ.get("OLLAMA_URL", "http://127.0.0.1:11434"))
        try:
            if args.diagnostics:
                setup = workspace.setup()
                setup["browser_smoke"] = validate(SMOKE, Stop(35))
                print(encode(setup))
                return int(not (setup["ollama"] and setup["models"] and setup["browser_smoke"]["status"] == "passed"))
            with Server(workspace, args.port, args.private_origin) as server:
                print(f"AI Duo is listening at {server.origin}", flush=True)
                if server.private:
                    print(f"Trusted private origin {server.private}", flush=True)
                print(f"One-use pairing code (10 minutes) {workspace.sessions.code}", flush=True)
                try:
                    server.serve_forever()
                except KeyboardInterrupt:
                    pass
        finally:
            workspace.close()
    except (Problem, OSError) as error:
        print(f"AI Duo could not start. {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
