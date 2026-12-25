"""Who is calling.

With FIREBASE_PROJECT_ID set, the browser must send a Firebase ID token. Without it (on your
own computer only) the browser sends a random id that it made up.
"""

import os
import re
from typing import Annotated

from fastapi import Header, HTTPException


def current_user(
    authorization: Annotated[str, Header()] = "",
    x_local_user: Annotated[str, Header()] = "",
) -> str:
    project = os.environ.get("FIREBASE_PROJECT_ID")
    if project:
        from google.auth.transport import requests
        from google.oauth2 import id_token

        token = authorization.removeprefix("Bearer ").strip()
        try:
            claims = id_token.verify_firebase_token(token, requests.Request(), audience=project)
            if claims["iss"] != f"https://securetoken.google.com/{project}":
                raise ValueError("wrong issuer")
            return claims["sub"]
        except (ValueError, KeyError, TypeError):
            raise HTTPException(401, "Please reload the page to sign in again.") from None
    # Cloud Run sets K_SERVICE. Never trust a made-up id there.
    if os.environ.get("K_SERVICE"):
        raise HTTPException(503, "Sign-in is not configured.")
    if not re.fullmatch(r"[0-9a-f-]{36}", x_local_user):
        raise HTTPException(401, "Please reload the page.")
    return f"local-{x_local_user}"
