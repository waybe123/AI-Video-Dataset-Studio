from starlette.responses import JSONResponse

from backend.auth_security import (
    load_auth_password,
    verify_credentials
)

from backend.auth_rate_limit import AuthRateLimiter


class AuthenticationMiddleware:

    def __init__(self, app):
        self.app = app
        self.password = load_auth_password()
        self.rate_limiter = AuthRateLimiter()

    async def reject_rate_limit(
        self, scope, receive, send, retry_after
    ):
        response = JSONResponse(
            {"detail": "Too many authentication attempts"},
            status_code=429,
            headers={
                "Retry-After": str(retry_after),
                "Cache-Control": "no-store"
            }
        )

        await response(scope, receive, send)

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
        client_id = str(client[0]) if client else "unknown"

        authorization_headers = [
            value.decode("latin-1")
            for key, value in scope.get("headers", [])
            if key.lower() == b"authorization"
        ]

        retry_after = self.rate_limiter.retry_after(
            client_id
        )

        if retry_after:
            await self.reject_rate_limit(
                scope, receive, send, retry_after
            )
            return

        authenticated = (
            len(authorization_headers) == 1
            and verify_credentials(
                authorization_headers[0],
                self.password
            )
        )

        if not authenticated:

            if authorization_headers:
                retry_after = (
                    self.rate_limiter.record_failure(
                        client_id
                    )
                )

                if retry_after:
                    await self.reject_rate_limit(
                        scope, receive, send, retry_after
                    )
                    return

            response = JSONResponse(
                {"detail": "Authentication required"},
                status_code=401,
                headers={
                    "WWW-Authenticate": (
                        'Basic realm="AI Video Dataset Studio", '
                        'charset="UTF-8"'
                    ),
                    "Cache-Control": "no-store"
                }
            )

            await response(scope, receive, send)
            return

        self.rate_limiter.record_success(client_id)

        await self.app(scope, receive, send)
