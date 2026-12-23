"""flight-authorizer: verifies the Supabase login. Spec: docs/subscription-api-auth.md."""
import json, os, urllib.request

DENY = {"isAuthorized": False}


def handler(event, context):
    scheme, _, token = (event.get("headers") or {}).get("authorization", "").partition(" ")
    if scheme.lower() != "bearer" or not token.strip():
        return DENY
    try:
        request = urllib.request.Request(
            os.environ["SUPABASE_URL"].rstrip("/") + "/auth/v1/user",
            headers={
                "apikey": os.environ["SUPABASE_PUBLISHABLE_KEY"],
                "Authorization": "Bearer " + token.strip(),
                "User-Agent": "flight-notifier/1.0",
            },
        )
        with urllib.request.urlopen(request, timeout=5) as response:
            user = json.loads(response.read())
    except Exception as error:
        print("auth check failed:", type(error).__name__, getattr(error, "code", ""))
        return DENY
    if not user.get("id") or not user.get("email") or not user.get("email_confirmed_at"):
        return DENY
    return {"isAuthorized": True, "context": {"sub": user["id"], "email": user["email"].lower()}}
