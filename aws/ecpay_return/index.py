"""flight-ecpay-return: ECPay's server-to-server result of the first charge. The only place that activates a subscription."""
import json
import os

import boto3

import ecpay
import lifecycle

REGION = "us-east-1"
sqs = boto3.client("sqs", region_name=REGION)
table = boto3.resource("dynamodb", region_name=REGION).Table("subscriptions")


def welcome(email, route, trade_no, amount, period_end):
    """Safe to repeat: flight-status-notification sends one email per order."""
    sqs.send_message(QueueUrl=os.environ["STATUS_QUEUE_URL"], MessageBody=json.dumps({
        "event_type": "welcome", "email": email, "route": route, "trade_no": trade_no,
        "amount": amount, "current_period_end": period_end,
    }))


def handler(event, context):
    config = ecpay.load_config()
    params = ecpay.parse_form(event)
    trade_no = params.get("MerchantTradeNo")
    if not ecpay.is_authentic(params, config):
        print("rejected, invalid CheckMacValue or merchant:", trade_no)
        return ecpay.reply("0|CheckMacValueInvalid", 400)
    if params.get("SimulatePaid") == "1":
        print("simulated payment, not activating:", trade_no)
        return ecpay.reply("1|OK")
    if params.get("RtnCode") != "1":
        print("payment failed:", trade_no, params.get("RtnCode"), params.get("RtnMsg"))
        return ecpay.reply("1|OK")

    email = params.get("CustomField1", "") + params.get("CustomField3", "") + params.get("CustomField4", "")
    route = params.get("CustomField2", "")
    key = {"email": email, "route": route}
    item = table.get_item(Key=key, ConsistentRead=True).get("Item") if email and route else None
    if not item:
        print("PAID WITHOUT A SUBSCRIPTION, refund by hand:", trade_no)
        return ecpay.reply("0|SubscriptionNotFound", 400)

    now = lifecycle.now()
    period_end = lifecycle.paid_until(params["PaymentDate"])
    # The buyer's browser also receives a signed copy of this result, so an order may only ever count once.
    if trade_no in item.get("used_trade_nos", set()):
        print("already processed:", trade_no)
        if trade_no == item.get("active_trade_no") and item.get("subscription_status") == "active":
            welcome(email, route, trade_no, params["TradeAmt"], period_end)
        return ecpay.reply("1|OK")
    if lifecycle.is_paid(item, now):
        # Paid twice, for example from two tabs. Keep the first order and stop this one from renewing.
        ecpay.stop_renewals(trade_no, config)
        print("DUPLICATE PAYMENT, refund by hand:", trade_no)
        return ecpay.reply("1|OK")

    # If another callback changed the row meanwhile this raises, and ECPay sends the result again.
    table.update_item(
        Key=key,
        UpdateExpression=(
            "SET subscription_status = :active, merchant_trade_no = :trade, active_trade_no = :trade, "
            "current_period_end = :end, activated_at = :now ADD used_trade_nos :trades"
        ),
        ConditionExpression=(
            "attribute_exists(email) AND (attribute_not_exists(subscription_status) OR subscription_status <> :active) "
            "AND (attribute_not_exists(used_trade_nos) OR NOT contains(used_trade_nos, :trade))"
        ),
        ExpressionAttributeValues={
            ":active": "active", ":trade": trade_no, ":end": period_end, ":now": now, ":trades": {trade_no},
        },
    )
    print("activated:", trade_no, route, "until", period_end)
    welcome(email, route, trade_no, params["TradeAmt"], period_end)
    return ecpay.reply("1|OK")
