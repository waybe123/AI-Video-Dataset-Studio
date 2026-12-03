from starlette.responses import JSONResponse


class LocalAccessMiddleware:

    def __init__(self, app, port):
        self.app = app
        self.allowed_host = f"127.0.0.1:{port}".encode("ascii")

    async def __call__(self, scope, receive, send):
        if scope["type"] == "websocket":
            await send({
                "type": "websocket.close",
                "code": 1008
            })
            return

        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        client = scope.get("client")

        headers = scope.get("headers", [])

        hosts = [
            value for key, value in headers
            if key.lower() == b"host"
        ]

        if (
            not client
            or client[0] != "127.0.0.1"
            or hosts != [self.allowed_host]
        ):
            response = JSONResponse(
                {"detail": "Local access only"},
                status_code=403,
                headers={"Cache-Control": "no-store"}
            )

            await response(scope, receive, send)
            return

        await self.app(scope, receive, send)
