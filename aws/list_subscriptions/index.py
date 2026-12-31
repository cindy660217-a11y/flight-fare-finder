"""flight-list-subscriptions: GET /subscriptions for the signed-in user."""
import json

import boto3
from boto3.dynamodb.conditions import Key

import ecpay
import lifecycle

table = boto3.resource("dynamodb", region_name="us-east-1").Table("subscriptions")


def signed_in_email(event):
    authorizer = event.get("requestContext", {}).get("authorizer", {})
    return (authorizer.get("lambda") or {}).get("email")


def respond(status, body):
    return {
        "statusCode": status,
        "headers": {"content-type": "application/json", "cache-control": "no-store"},
        "body": json.dumps(body, ensure_ascii=False),
    }


def handler(event, context):
    email = signed_in_email(event)
    if not email:
        return respond(401, {"error": "unauthorized"})
    items = table.query(KeyConditionExpression=Key("email").eq(email)).get("Items", [])
    config = ecpay.load_config()
    now = lifecycle.now()
    return respond(200, {
        "monthly_price": int(config["amount"]),
        "test_mode": config["env"] != "prod",
        "subscriptions": [
            {
                "plan_name": item["plan_name"],
                "route": item["route"],
                "target_price": int(item["target_price"]),
                "currency": item["currency"],
                "updated_at": item["updated_at"],
                "subscription_status": lifecycle.current_status(item, now),
                "current_period_end": item.get("current_period_end"),
            }
            for item in items
        ]
    })
