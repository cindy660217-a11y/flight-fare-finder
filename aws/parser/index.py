"""flight-parser: fetches one route's cheapest fare for next month and queues every paying subscriber whose target is met."""
import json
import os
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone

import boto3
from boto3.dynamodb.conditions import Attr
from botocore.exceptions import ClientError

import lifecycle

REGION = "us-east-1"
TAIPEI = timezone(timedelta(hours=8))
secrets = boto3.client("secretsmanager", region_name=REGION)
sqs = boto3.client("sqs", region_name=REGION)
table = boto3.resource("dynamodb", region_name=REGION).Table("subscriptions")


def next_month(today=None):
    today = today or datetime.now(TAIPEI)
    year, month = (today.year + 1, 1) if today.month == 12 else (today.year, today.month + 1)
    return f"{year}-{month:02d}"


def fetch_cheapest(origin, destination, month, token, currency):
    """Return the cheapest offer, or None when there is none or the API fails."""
    query = urllib.parse.urlencode(
        {"origin": origin, "destination": destination, "depart_date": month, "currency": currency}
    )
    request = urllib.request.Request(
        f"https://api.travelpayouts.com/v1/prices/cheap?{query}",
        headers={
            "X-Access-Token": token,
            "User-Agent": "Mozilla/5.0 (compatible; flight-notifier/1.0)",
            "Accept": "application/json",
        },
    )
    try:
        with urllib.request.urlopen(request, timeout=10) as response:
            body = json.loads(response.read())
    except Exception as error:
        print("fare request failed:", currency, type(error).__name__, getattr(error, "code", ""))
        return None
    offers = (body.get("data") or {}).get(destination) if body.get("success") else None
    if not offers:
        return None
    best = min(offers.values(), key=lambda offer: offer["price"])
    return {
        "price": best["price"],
        "currency": currency.upper(),
        "airline": best.get("airline"),
        "depart_date": best.get("departure_at"),
        "return_date": best.get("return_at"),
    }


def subscribers(route):
    options = {"FilterExpression": Attr("route").eq(route)}
    while True:
        page = table.scan(**options)
        yield from page.get("Items", [])
        if "LastEvaluatedKey" not in page:
            return
        options["ExclusiveStartKey"] = page["LastEvaluatedKey"]


def retire(item):
    """Mark a cancelled subscription as expired once its paid period is over."""
    try:
        table.update_item(
            Key={"email": item["email"], "route": item["route"]},
            UpdateExpression="SET subscription_status = :expired",
            ConditionExpression="subscription_status = :cancelled AND current_period_end = :end",
            ExpressionAttributeValues={
                ":expired": "expired", ":cancelled": "cancelled", ":end": item["current_period_end"],
            },
        )
    except ClientError as error:
        if error.response["Error"]["Code"] != "ConditionalCheckFailedException":
            raise


def handler(event, context):
    origin, destination, route = event["origin"], event["destination"], event["route"]
    secret = secrets.get_secret_value(SecretId="flight/travelpayouts")
    token = json.loads(secret["SecretString"])["token"]
    month = next_month()

    cheapest = fetch_cheapest(origin, destination, month, token, "twd")
    if not cheapest:
        print("no TWD fare for", route, month, "- skipping")
        return {"route": route, "month": month, "cheapest": None, "matched": 0}
    # USD only adds a line to the email, so a failure here never blocks the alert.
    cheapest_usd = fetch_cheapest(origin, destination, month, token, "usd")
    print(route, month, cheapest["price"], "TWD", cheapest_usd["price"] if cheapest_usd else "-", "USD")

    queue_url = None
    matched = unpaid = 0
    now = lifecycle.now()
    for item in subscribers(route):
        status = lifecycle.current_status(item, now)
        if status == "expired" and item["subscription_status"] == "cancelled":
            retire(item)
        # The paywall: active, or cancelled with paid time left.
        if status not in ("active", "cancelled"):
            unpaid += 1
            continue
        if item["target_price"] < cheapest["price"]:
            continue
        message = {
            "email": item["email"],
            "route": route,
            "plan_name": item.get("plan_name"),
            "target_price": int(item["target_price"]),
            "cheapest": cheapest,
        }
        if cheapest_usd:
            message["cheapest_usd"] = cheapest_usd
        queue_url = queue_url or sqs.get_queue_url(QueueName=os.environ["FARE_QUEUE"])["QueueUrl"]
        sqs.send_message(QueueUrl=queue_url, MessageBody=json.dumps(message))
        matched += 1
    print(route, "matched", matched, "skipped unpaid", unpaid)
    return {"route": route, "month": month, "cheapest": cheapest["price"], "matched": matched}
