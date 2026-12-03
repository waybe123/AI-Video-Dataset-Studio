from backend.upload_disk_guard import validate_stream_disk_capacity
from backend.upload_disk_guard import validate_upload_disk_capacity
from starlette.responses import JSONResponse
from starlette.exceptions import HTTPException
from backend.upload_config import MAX_REQUEST_SIZE


class UploadRequestLimitMiddleware:

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if (
            scope["type"] != "http"
            or scope.get("method") != "POST"
            or scope.get("path", "").rstrip("/") not in {
                "/api/uploads/video",
                "/api/uploads/videos"
            }
        ):
            await self.app(scope, receive, send)
            return

        headers = dict(scope.get("headers", []))
        content_length = headers.get(b"content-length")

        if content_length is not None:
            try:
                declared_size = int(content_length)

                if declared_size < 0:
                    raise ValueError

            except ValueError:
                response = JSONResponse(
                    {"detail": "Invalid Content-Length"},
                    status_code=400
                )
                await response(scope, receive, send)
                return

            if declared_size > MAX_REQUEST_SIZE:
                response = JSONResponse(
                    {"detail": "Upload request is too large"},
                    status_code=413
                )
                await response(scope, receive, send)
                return

        try:
            validate_upload_disk_capacity(
                declared_size
                if content_length is not None
                else MAX_REQUEST_SIZE
            )
        except OSError:
            response = JSONResponse(
                {"detail": "Insufficient disk space for upload"},
                status_code=507
            )
            await response(scope, receive, send)
            return

        received_bytes = 0
        limit_exceeded = False
        disk_exhausted = False

        async def limited_receive():
            nonlocal received_bytes, limit_exceeded, disk_exhausted

            message = await receive()

            if message["type"] == "http.request":
                received_bytes += len(message.get("body", b""))

                if received_bytes > MAX_REQUEST_SIZE:
                    limit_exceeded = True
                    raise HTTPException(
                        status_code=413,
                        detail="Upload request is too large"
                    )

                try:
                    validate_stream_disk_capacity(
                        len(message.get("body", b""))
                    )
                except OSError:
                    disk_exhausted = True
                    raise HTTPException(
                        status_code=507,
                        detail="Insufficient disk space for upload"
                    )

            return message

        async def limited_send(message):
            if limit_exceeded or disk_exhausted:
                if message["type"] == "http.response.start":
                    await send({
                        "type": "http.response.start",
                        "status": 507 if disk_exhausted else 413,
                        "headers": [
                            (b"content-type", b"application/json")
                        ]
                    })
                elif message["type"] == "http.response.body":
                    if not message.get("more_body", False):
                        await send({
                            "type": "http.response.body",
                            "body": (
                                b'{"detail":"Insufficient disk space for upload"}'
                                if disk_exhausted else
                                b'{"detail":"Upload request is too large"}'
                            ),
                            "more_body": False
                        })
                return

            await send(message)

        await self.app(scope, limited_receive, limited_send)
