"""flight-cancel-subscription: POST /cancel {route} for the signed-in user. Alerts continue until the paid period ends."""
import base64
import json
import os
from datetime import datetime, timezone

import boto3
from botocore.exceptions import ClientError

import ecpay
import lifecycle

REGION = "us-east-1"
sqs = boto3.client("sqs", region_name=REGION)
table = boto3.resource("dynamodb", region_name=REGION).Table("subscriptions")


def signed_in_email(event):
    authorizer = event.get("requestContext", {}).get("authorizer", {})
    return (authorizer.get("lambda") or {}).get("email")


def respond(status, body):
    return {"statusCode": status, "headers": {"content-type": "application/json"}, "body": json.dumps(body)}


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
    route = body.get("route") if isinstance(body, dict) else None
    if not isinstance(route, str) or not route:
        return respond(400, {"error": "invalid_route"})

    key = {"email": email, "route": route}
    item = table.get_item(Key=key, ConsistentRead=True).get("Item", {})
    if item.get("subscription_status") != "active":
        return respond(409, {"error": "not_active"})
    trade_no = item["active_trade_no"]
    try:
        ecpay.stop_renewals(trade_no, ecpay.load_config())
    except Exception as error:
        # Never show "cancelled" while ECPay may still be charging the card.
        print("cancel failed:", trade_no, type(error).__name__, error)
        return respond(502, {"error": "ecpay_unavailable"})

    period_end = item.get("current_period_end") or lifecycle.one_month_after(datetime.now(timezone.utc))
    try:
        table.update_item(
            Key=key,
            UpdateExpression=(
                "SET subscription_status = :cancelled, cancelled_at = :now, "
                "current_period_end = if_not_exists(current_period_end, :end)"
            ),
            ConditionExpression="subscription_status = :active AND active_trade_no = :trade",
            ExpressionAttributeValues={
                ":cancelled": "cancelled", ":now": lifecycle.now(), ":end": period_end,
                ":active": "active", ":trade": trade_no,
            },
        )
    except ClientError as error:
        if error.response["Error"]["Code"] != "ConditionalCheckFailedException":
            raise
        return respond(409, {"error": "not_active"})
    sqs.send_message(QueueUrl=os.environ["STATUS_QUEUE_URL"], MessageBody=json.dumps({
        "event_type": "cancel", "email": email, "route": route, "trade_no": trade_no,
        "current_period_end": period_end,
    }))
    return respond(200, {"route": route, "subscription_status": "cancelled", "current_period_end": period_end})
