"""ECPay helpers, bundled into every function that talks to ECPay."""
import base64
import hashlib
import hmac
import json
import time
import urllib.parse
import urllib.request

import boto3

HOSTS = {"stage": "https://payment-stage.ecpay.com.tw", "prod": "https://payment.ecpay.com.tw"}
CANCELLED = "1"
ALREADY_CANCELLED = "90100149"
UNKNOWN_ORDER = "90100150"
secrets = boto3.client("secretsmanager", region_name="us-east-1")


def load_config():
    """merchant_id, hash_key, hash_iv, env ("stage" or "prod"), and amount (monthly price in TWD)."""
    return json.loads(secrets.get_secret_value(SecretId="flight/ecpay")["SecretString"])


def url_encode(text):
    """ECPay's variant of .NET URL encoding."""
    encoded = urllib.parse.quote_plus(text).replace("~", "%7E").lower()
    for escaped, char in (("%2d", "-"), ("%5f", "_"), ("%2e", "."), ("%21", "!"), ("%2a", "*"), ("%28", "("), ("%29", ")")):
        encoded = encoded.replace(escaped, char)
    return encoded


def check_mac_value(params, config):
    # ECPay signs empty fields too, so they have to stay in.
    fields = sorted(((k, v) for k, v in params.items() if k != "CheckMacValue"), key=lambda field: field[0].lower())
    query = "&".join(f"{key}={value}" for key, value in fields)
    raw = f"HashKey={config['hash_key']}&{query}&HashIV={config['hash_iv']}"
    return hashlib.sha256(url_encode(raw).encode()).hexdigest().upper()


def sign(params, config):
    return {**params, "CheckMacValue": check_mac_value(params, config)}


def is_authentic(params, config):
    received = params.get("CheckMacValue", "").upper().encode()
    return hmac.compare_digest(received, check_mac_value(params, config).encode()) and \
        params.get("MerchantID") == config["merchant_id"]


def parse_form(event):
    raw = event.get("body") or ""
    if event.get("isBase64Encoded"):
        raw = base64.b64decode(raw).decode("utf-8")
    return dict(urllib.parse.parse_qsl(raw, keep_blank_values=True))


def reply(body, status=200):
    """ECPay only accepts the exact plain text 1|OK, and resends the callback otherwise."""
    return {"statusCode": status, "headers": {"content-type": "text/plain; charset=utf-8"}, "body": body}


def _post(path, params, config):
    request = urllib.request.Request(
        HOSTS[config["env"]] + path,
        data=urllib.parse.urlencode(sign({**params, "TimeStamp": str(int(time.time()))}, config)).encode(),
        headers={"User-Agent": "flight-notifier/1.0"},
    )
    with urllib.request.urlopen(request, timeout=10) as response:
        return response.read().decode("utf-8")


def stop_renewals(trade_no, config):
    """Stop future charges. Raises unless ECPay confirms that nothing more will be charged."""
    answer = dict(urllib.parse.parse_qsl(_post(
        "/Cashier/CreditCardPeriodAction",
        {"MerchantID": config["merchant_id"], "MerchantTradeNo": trade_no, "Action": "Cancel"},
        config,
    ), keep_blank_values=True))
    print("ECPay cancel", trade_no, answer.get("RtnCode"), answer.get("RtnMsg"))
    if answer.get("RtnCode") not in (CANCELLED, ALREADY_CANCELLED, UNKNOWN_ORDER):
        raise RuntimeError("ECPay did not cancel the order")


def has_ended(trade_no, config):
    """True when ECPay has terminated or completed the recurring order."""
    order = json.loads(_post(
        "/Cashier/QueryCreditCardPeriodInfo",
        {"MerchantID": config["merchant_id"], "MerchantTradeNo": trade_no},
        config,
    ))
    return str(order.get("ExecStatus")) in ("0", "2")
