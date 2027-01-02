"""Bounded admission request bodies and non-cacheable responses at the ASGI boundary."""

from fastapi.responses import JSONResponse


class AdmissionRequestLimit:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or not (
            scope["path"] == "/api/v1/admissions/enquiries"
            or scope["path"].startswith("/api/v1/staff/")
            or scope["path"].startswith("/api/v1/player/")
        ):
            return await self.app(scope, receive, send)

        async def no_store(message):
            if message["type"] == "http.response.start":
                headers = [
                    (key, value)
                    for key, value in message.get("headers", [])
                    if key.lower() != b"cache-control"
                ]
                message = {
                    **message,
                    "headers": [*headers, (b"cache-control", b"no-store")],
                }
            await send(message)

        if scope["method"] not in ("POST", "PATCH", "PUT"):
            return await self.app(scope, receive, no_store)
        chunks = []
        size = 0
        while True:
            message = await receive()
            if message["type"] == "http.disconnect":
                return
            chunk = message.get("body", b"")
            size += len(chunk)
            if size > 8192:
                return await JSONResponse(
                    status_code=413, content={"detail": "Request is too large."}
                )(scope, receive, no_store)
            chunks.append(chunk)
            if not message.get("more_body", False):
                break
        delivered = False

        async def replay():
            nonlocal delivered
            if not delivered:
                delivered = True
                return {
                    "type": "http.request",
                    "body": b"".join(chunks),
                    "more_body": False,
                }
            return await receive()

        await self.app(scope, replay, no_store)
