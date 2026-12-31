"""flight-ecpay-period: ECPay's server-to-server result of every charge after the first."""
import boto3
from botocore.exceptions import ClientError

import ecpay
import lifecycle

table = boto3.resource("dynamodb", region_name="us-east-1").Table("subscriptions")


def update(key, trade_no, expression, condition, values):
    """Update the row unless it has moved on to another order or already has this result."""
    try:
        table.update_item(
            Key=key,
            UpdateExpression=expression,
            ConditionExpression=f"active_trade_no = :trade AND ({condition})",
            ExpressionAttributeValues={":trade": trade_no, **values},
        )
        return True
    except ClientError as error:
        if error.response["Error"]["Code"] != "ConditionalCheckFailedException":
            raise
        return False


def handler(event, context):
    config = ecpay.load_config()
    params = ecpay.parse_form(event)
    trade_no = params.get("MerchantTradeNo")
    if not ecpay.is_authentic(params, config):
        print("rejected, invalid CheckMacValue or merchant:", trade_no)
        return ecpay.reply("0|CheckMacValueInvalid", 400)
    if params.get("SimulatePaid") == "1":
        print("simulated renewal, not recorded:", trade_no)
        return ecpay.reply("1|OK")

    key = {
        "email": params.get("CustomField1", "") + params.get("CustomField3", "") + params.get("CustomField4", ""),
        "route": params.get("CustomField2", ""),
    }
    if not key["email"] or not key["route"]:
        return ecpay.reply("0|SubscriptionNotFound", 400)

    if params.get("RtnCode") == "1":
        if not params.get("ProcessDate"):
            return ecpay.reply("0|ProcessDateMissing", 400)
        period_end = lifecycle.paid_until(params["ProcessDate"])
        renewed = update(
            key, trade_no, "SET current_period_end = :end", "current_period_end < :end", {":end": period_end},
        )
        print("renewed" if renewed else "renewal ignored:", trade_no, "until", period_end,
              "charges:", params.get("TotalSuccessTimes"))
        return ecpay.reply("1|OK")

    # ECPay retries a failed charge and ends the order after six failures in a row, so one failure changes nothing.
    print("renewal failed:", trade_no, params.get("RtnCode"), params.get("RtnMsg"))
    if ecpay.has_ended(trade_no, config):
        expired = update(
            key, trade_no, "SET subscription_status = :expired", "subscription_status = :active",
            {":expired": "expired", ":active": "active"},
        )
        print("order ended:", trade_no, "expired" if expired else "row unchanged")
    return ecpay.reply("1|OK")
