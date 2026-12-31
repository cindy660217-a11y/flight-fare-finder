"""flight-save-subscription: POST /subscribe {plan_name, target_price} for the signed-in user.

A paid subscription is updated in place and answered with JSON. Anything else is saved as
pending_payment and answered with an HTML form that sends the browser to ECPay's cashier.
Only flight-ecpay-return may mark a subscription as paid.
"""
import base64
import html
import json
import os
import uuid
from datetime import datetime
from decimal import Decimal

import boto3
from botocore.exceptions import ClientError

import ecpay
import lifecycle

PLANS = {
    "tokyo": {"origin": "TPE", "destination": "TYO", "city": "東京"},
    "seoul": {"origin": "TPE", "destination": "SEL", "city": "首爾"},
    "london": {"origin": "TPE", "destination": "LON", "city": "倫敦"},
}
MAX_TARGET_TWD = 1_000_000
CUSTOM_FIELD_LENGTH = 50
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


def new_trade_no():
    """Unique, letters and digits only, 20 characters at most."""
    return "FP" + datetime.now(lifecycle.TAIPEI).strftime("%y%m%d%H%M%S") + uuid.uuid4().hex[:6].upper()


def checkout_page(email, route, city, trade_no, config):
    api, amount = os.environ["API_URL"], str(config["amount"])
    fields = ecpay.sign({
        "MerchantID": config["merchant_id"],
        "MerchantTradeNo": trade_no,
        "MerchantTradeDate": datetime.now(lifecycle.TAIPEI).strftime("%Y/%m/%d %H:%M:%S"),
        "PaymentType": "aio",
        "ChoosePayment": "Credit",
        "EncryptType": "1",
        "TotalAmount": amount,
        "PeriodAmount": amount,
        "PeriodType": "M",
        "Frequency": "1",
        "ExecTimes": "999",  # the maximum; ECPay has no endless subscription
        "ItemName": f"機票降價通知月費 台北到{city}",
        "TradeDesc": "機票降價通知月費",
        "ReturnURL": f"{api}/ecpay-return",
        "PeriodReturnURL": f"{api}/ecpay-period",
        "OrderResultURL": f"{api}/ecpay-result",
        "ClientBackURL": f"{os.environ['SITE_URL']}/app",
        # How the callbacks find the subscription. ECPay allows 50 characters per field, emails can be longer.
        "CustomField1": email[:CUSTOM_FIELD_LENGTH],
        "CustomField2": route,
        "CustomField3": email[CUSTOM_FIELD_LENGTH:2 * CUSTOM_FIELD_LENGTH],
        "CustomField4": email[2 * CUSTOM_FIELD_LENGTH:],
    }, config)
    inputs = "".join(
        f'<input type="hidden" name="{name}" value="{html.escape(value)}">' for name, value in fields.items()
    )
    return {
        "statusCode": 200,
        "headers": {"content-type": "text/html; charset=utf-8", "cache-control": "no-store"},
        "body": (
            '<!doctype html><html lang="zh-Hant"><head><meta charset="utf-8"><title>前往綠界付款</title></head><body>'
            f'<form action="{ecpay.HOSTS[config["env"]]}/Cashier/AioCheckOut/V5" method="post">{inputs}'
            "<noscript><button>前往綠界付款</button></noscript></form>"
            "<p>正在前往綠界付款頁…</p><script>document.forms[0].submit()</script></body></html>"
        ),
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
    if len(email) > 3 * CUSTOM_FIELD_LENGTH:
        return respond(400, {"error": "email_too_long"})

    plan = PLANS[plan_name]
    route = f"{plan['origin']}-{plan['destination']}"
    key = {"email": email, "route": route}
    now = lifecycle.now()
    item = table.get_item(Key=key, ConsistentRead=True).get("Item", {})
    try:
        if lifecycle.is_paid(item, now):
            table.update_item(
                Key=key,
                UpdateExpression="SET target_price = :target, updated_at = :now",
                ConditionExpression="subscription_status IN (:active, :cancelled)",
                ExpressionAttributeValues={
                    ":target": Decimal(target), ":now": now, ":active": "active", ":cancelled": "cancelled",
                },
            )
            return respond(200, {"plan_name": plan_name, "route": route, "target_price": target, "currency": "TWD"})

        config = ecpay.load_config()
        trade_no = new_trade_no()
        table.update_item(
            Key=key,
            UpdateExpression=(
                "SET plan_name = :plan, origin = :origin, destination = :destination, "
                "target_price = :target, currency = :currency, updated_at = :now, "
                "created_at = if_not_exists(created_at, :now), "
                "subscription_status = :pending, merchant_trade_no = :trade"
            ),
            # A payment that lands between the read and this write must not be undone.
            ConditionExpression=(
                "attribute_not_exists(subscription_status) OR subscription_status IN (:pending, :expired) "
                "OR (subscription_status = :cancelled AND current_period_end < :now)"
            ),
            ExpressionAttributeValues={
                ":plan": plan_name,
                ":origin": plan["origin"],
                ":destination": plan["destination"],
                ":target": Decimal(target),
                ":currency": "TWD",
                ":now": now,
                ":pending": "pending_payment",
                ":expired": "expired",
                ":cancelled": "cancelled",
                ":trade": trade_no,
            },
        )
    except ClientError as error:
        if error.response["Error"]["Code"] != "ConditionalCheckFailedException":
            raise
        return respond(409, {"error": "subscription_changed"})
    return checkout_page(email, route, plan["city"], trade_no, config)
