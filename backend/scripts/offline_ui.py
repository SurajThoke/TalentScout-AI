"""Local synthetic HTTP server for browser testing only. No production routes change."""
import argparse
from contextlib import nullcontext
from unittest.mock import patch

import uvicorn

from scripts.demo_api import synthetic


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--blocked", action="store_true", help="Inject persistent assembly failure")
    blocked = parser.parse_args().blocked
    with synthetic(allowed_origins=["http://127.0.0.1:5173", "http://localhost:5173",
                                    "http://127.0.0.1:5183"], heartbeat_seconds=1) as app:
        # Use a distinct route for the fixture marker so normal health stays unchanged.
        @app.get("/api/demo")
        async def mode():
            return {"synthetic": True}

        print("SYNTHETIC ONLY - Python Developer / Bangalore fixture")
        failure = patch("app.services.report_generation.assemble", side_effect=ValueError("synthetic"))
        with failure if blocked else nullcontext():
            uvicorn.run(app, host="127.0.0.1", port=8014 if blocked else 8013, ws="none",
                        timeout_graceful_shutdown=3)


if __name__ == "__main__":
    main()
