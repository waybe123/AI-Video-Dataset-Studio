import os
import hmac
import base64
import binascii


def load_auth_password():
    password = os.environ.get(
        "DATASET_STUDIO_PASSWORD", ""
    )

    if len(password) < 16:
        raise RuntimeError(
            "DATASET_STUDIO_PASSWORD must contain "
            "at least 16 characters"
        )

    return password


def verify_credentials(
    authorization,
    expected_password
):
    if not isinstance(authorization, str):
        return False

    if len(authorization) > 4096:
        return False

    try:
        scheme, encoded = authorization.split(" ", 1)

        if scheme.lower() != "basic":
            return False

        decoded = base64.b64decode(
            encoded,
            validate=True
        ).decode("utf-8")

        username, password = decoded.split(":", 1)

        username_valid = hmac.compare_digest(
            username.encode("utf-8"),
            b"studio"
        )

        password_valid = hmac.compare_digest(
            password.encode("utf-8"),
            expected_password.encode("utf-8")
        )

        return username_valid and password_valid

    except (
        ValueError,
        UnicodeError,
        binascii.Error
    ):
        return False
