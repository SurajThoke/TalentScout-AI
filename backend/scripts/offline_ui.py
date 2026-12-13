"""Local synthetic HTTP server for browser testing only. No production routes change."""
import uvicorn

from scripts.demo_api import synthetic


def main():
    with synthetic(allowed_origins=["http://127.0.0.1:5173", "http://localhost:5173",
                                    "http://127.0.0.1:5183"], heartbeat_seconds=1) as app:
        # Use a distinct route for the fixture marker so normal health stays unchanged.
        @app.get("/api/demo")
        async def mode():
            return {"synthetic": True}

        print("SYNTHETIC ONLY - Python Developer / Bangalore fixture")
        uvicorn.run(app, host="127.0.0.1", port=8013, ws="none", timeout_graceful_shutdown=3)


if __name__ == "__main__":
    main()
