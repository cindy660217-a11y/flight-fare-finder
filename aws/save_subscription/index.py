"""flight-save-subscription: POST /subscribe {plan_name, target_price} for the signed-in user."""
import base64
import json
from datetime import datetime, timezone
from decimal import Decimal

import boto3

PLANS = {
    "tokyo": {"origin": "TPE", "destination": "TYO"},
    "seoul": {"origin": "TPE", "destination": "SEL"},
    "london": {"origin": "TPE", "destination": "LON"},
}
MAX_TARGET_TWD = 1_000_000
table = boto3.resource("dynamodb", region_name="us-east-1").Table("subscriptions")


def signed_in_email(event):
    authorizer = event.get("requestContext", {}).get("authorizer", {})
    return (authorizer.get("lambda") or {}).get("email")


def respond(status, body):
    return {
        "statusCode": status,
        "headers": {"content-type": "application/json"},
        "body": json.dumps(body, ensure_ascii=False),
    }


def handler(event, context):
    email = signed_in_email(event)
    if not email:
        return respond(401, {"error": "unauthorized"})

    try:
        raw = event.get("body") or "{}"
        if event.get("isBase64Encoded"):
            raw = base64.b64decode(raw).decode("utf-8")
        body = json.loads(raw)
    except ValueError:
        return respond(400, {"error": "invalid_json"})
    if not isinstance(body, dict):
        return respond(400, {"error": "invalid_json"})

    plan_name = body.get("plan_name")
    if not isinstance(plan_name, str) or plan_name not in PLANS:
        return respond(400, {"error": "invalid_plan"})
    target = body.get("target_price")
    # bool is a subclass of int, so `type(...) is int` keeps True out.
    if type(target) is not int or not 1 <= target <= MAX_TARGET_TWD:
        return respond(400, {"error": "invalid_target_price"})

    plan = PLANS[plan_name]
    route = f"{plan['origin']}-{plan['destination']}"
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    table.update_item(
        Key={"email": email, "route": route},
        UpdateExpression=(
            "SET plan_name = :plan, origin = :origin, destination = :destination, "
            "target_price = :target, currency = :currency, updated_at = :now, "
            "created_at = if_not_exists(created_at, :now)"
        ),
        ExpressionAttributeValues={
            ":plan": plan_name,
            ":origin": plan["origin"],
            ":destination": plan["destination"],
            ":target": Decimal(target),
            ":currency": "TWD",
            ":now": now,
        },
    )
    return respond(200, {"plan_name": plan_name, "route": route, "target_price": target, "currency": "TWD"})
