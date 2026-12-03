from starlette.responses import JSONResponse


class CSRFMiddleware:

    SAFE_METHODS = {
        "GET",
        "HEAD",
        "OPTIONS"
    }

    async def __call__(self, scope, receive, send):
        if (
            scope["type"] != "http"
            or scope.get("method") in self.SAFE_METHODS
        ):
            await self.app(scope, receive, send)
            return

        headers = scope.get("headers", [])

        csrf_headers = [
            value
            for key, value in headers
            if key.lower() == b"x-dataset-studio"
        ]

        fetch_site = [
            value.lower()
            for key, value in headers
            if key.lower() == b"sec-fetch-site"
        ]

        if (
            csrf_headers != [b"1"]
            or b"cross-site" in fetch_site
        ):
            response = JSONResponse(
                {"detail": "CSRF protection rejected request"},
                status_code=403,
                headers={"Cache-Control": "no-store"}
            )

            await response(scope, receive, send)
            return

        await self.app(scope, receive, send)

    def __init__(self, app):
        self.app = app
