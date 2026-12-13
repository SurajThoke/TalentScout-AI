from fastapi.responses import JSONResponse

from app.schemas.api import Problem


class RequestBounds:
    """Limit even chunked bodies before JSON decoding. Leave response streaming intact."""
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or not scope["path"].startswith("/api/v1/"):
            return await self.app(scope, receive, send)

        async def private(message):
            if message["type"] == "http.response.start":
                headers = message["headers"]
                if not any(k == b"cache-control" for k, _ in headers):
                    headers.append((b"cache-control", b"no-store"))
                headers.append((b"x-content-type-options", b"nosniff"))
            await send(message)

        if scope["method"] != "POST":
            return await self.app(scope, receive, private)
        body = bytearray()
        while True:
            message = await receive()
            if message["type"] == "http.disconnect":
                return
            body.extend(message["body"])
            if len(body) > 65536:
                error = Problem(code="too_large", message="Payload exceeds 64 KiB.")
                return await JSONResponse(error.model_dump(), 413)(scope, receive, private)
            if not message.get("more_body"):
                break

        async def buffered():
            return {"type": "http.request", "body": bytes(body), "more_body": False}

        await self.app(scope, buffered, private)
