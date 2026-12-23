"""flight-fare-notification: consumes flight-fare-queue, skips recent duplicates, and emails the alert via Resend."""
import html
import json
import os
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone
from decimal import Decimal

import boto3
from boto3.dynamodb.conditions import Key

REGION = "us-east-1"
CITIES = {"TPE": "台北", "TYO": "東京", "SEL": "首爾", "LON": "倫敦"}
secrets = boto3.client("secretsmanager", region_name=REGION)
history = boto3.resource("dynamodb", region_name=REGION).Table("notification_history")


# --- email -----------------------------------------------------------------

def twd(amount):
    return f"NT${int(amount):,}"


def route_name(route):
    origin, destination = route.split("-")
    return f"{CITIES.get(origin, origin)} → {CITIES.get(destination, destination)}"


def day(value):
    return datetime.fromisoformat(value.replace("Z", "+00:00")) if value else None


def travel_dates(fare):
    days = [d.strftime("%Y/%m/%d") for d in (day(fare.get("depart_date")), day(fare.get("return_date"))) if d]
    return " – ".join(days)


def booking_url(route, fare):
    """Aviasales search link: ORIGIN DDMM DESTINATION DDMM, then the number of adults."""
    origin, destination = route.split("-")
    depart, back = day(fare.get("depart_date")), day(fare.get("return_date"))
    if not depart:
        return "https://www.aviasales.com/?currency=twd"
    path = f"{origin}{depart:%d%m}{destination}{f'{back:%d%m}' if back else ''}1"
    return f"https://www.aviasales.com/search/{path}?currency=twd"


def subject(route, fare):
    return f"✈️ {route_name(route)} 降價通知！{twd(fare['price'])} 已達標"


def render_text(route, fare, target_price, usd_price=None):
    lines = [f"{route_name(route)} 降價了！", "", f"目前最低票價：{twd(fare['price'])}"]
    if usd_price is not None:
        lines.append(f"約 US${usd_price:,}")
    lines.append(f"你的目標價：{twd(target_price)}")
    if travel_dates(fare):
        lines.append(f"日期：{travel_dates(fare)}")
    if fare.get("airline"):
        lines.append(f"航空公司：{fare['airline']}")
    lines += ["", f"立即訂購：{booking_url(route, fare)}", "", "票價隨時變動，請以訂票網站顯示的為準。"]
    return "\n".join(lines)


def render_html(route, fare, target_price, usd_price=None):
    details = [f"你的目標價：{twd(target_price)}"]
    if travel_dates(fare):
        details.append(f"日期：{travel_dates(fare)}")
    if fare.get("airline"):
        details.append(f"航空公司：{html.escape(str(fare['airline']))}")
    usd = f'<p style="margin:4px 0 0;color:#584e49;font-size:14px">約 US${usd_price:,}</p>' if usd_price is not None else ""
    return (
        '<div style="max-width:480px;margin:0 auto;padding:28px;background:#e8e2da;color:#2b2422;'
        'font-family:-apple-system,\'Noto Sans TC\',sans-serif">'
        f'<p style="margin:0;font-size:16px">{html.escape(route_name(route))} 降價了！</p>'
        f'<p style="margin:16px 0 0;font-size:36px;font-weight:700;color:#a02c17">{twd(fare["price"])}</p>'
        f"{usd}"
        f'<p style="margin:20px 0;font-size:14px;line-height:1.9">{"<br>".join(details)}</p>'
        f'<a href="{html.escape(booking_url(route, fare))}" style="display:inline-block;padding:12px 24px;'
        'border-radius:999px;background:#a02c17;color:#fbf5ec;font-weight:600;text-decoration:none">立即訂購</a>'
        '<p style="margin:24px 0 0;font-size:12px;color:#584e49">票價隨時變動，請以訂票網站顯示的為準。</p>'
        "</div>"
    )


# --- sending ---------------------------------------------------------------

def should_send(last, price, now):
    """Send when nothing went out within the floor, or when the fare fell a lot further since."""
    if not last:
        return True
    if now - datetime.fromisoformat(last["sent_at"]) >= timedelta(hours=float(os.environ["NOTIFY_FLOOR_HOURS"])):
        return True
    drop = float(last["price"]) - price
    return (
        drop >= float(last["price"]) * float(os.environ["REALERT_PCT"]) / 100
        or drop >= float(os.environ["REALERT_ABS_TWD"])
    )


def send_email(message, idempotency_key):
    """Return the Resend id, or None when Resend rejects the email for good. Raises on temporary failures."""
    secret = json.loads(secrets.get_secret_value(SecretId="flight/resend")["SecretString"])
    route, fare, target = message["route"], message["cheapest"], message["target_price"]
    usd_price = (message.get("cheapest_usd") or {}).get("price")
    request = urllib.request.Request(
        "https://api.resend.com/emails",
        data=json.dumps({
            "from": secret["from"],
            "to": message["email"],
            "subject": subject(route, fare),
            "html": render_html(route, fare, target, usd_price),
            "text": render_text(route, fare, target, usd_price),
        }).encode(),
        headers={
            "Authorization": f"Bearer {secret['api_key']}",
            "Content-Type": "application/json",
            "User-Agent": "Mozilla/5.0 (compatible; flight-notifier/1.0)",
            # SQS can deliver a message twice; Resend sends only once per key.
            "Idempotency-Key": idempotency_key,
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=10) as response:
            return json.loads(response.read())["id"]
    except urllib.error.HTTPError as error:
        if error.code == 429 or error.code >= 500:
            raise
        print("dropped, Resend rejected the email:", error.code)
        return None


def process(record):
    message = json.loads(record["body"])
    route, price = message["route"], message["cheapest"]["price"]
    pk = f"{message['email']}#{route}"
    now = datetime.now(timezone.utc)
    rows = history.query(KeyConditionExpression=Key("pk").eq(pk), ScanIndexForward=False, Limit=1).get("Items", [])
    if not should_send(rows[0] if rows else None, price, now):
        print("skipped (deduped)", route, price)
        return
    email_id = send_email(message, record["messageId"])
    if not email_id:
        return
    history.put_item(Item={
        "pk": pk,
        "sent_at": now.isoformat(timespec="seconds"),
        "email": message["email"],
        "route": route,
        "price": Decimal(str(price)),
        "currency": "TWD",
    })
    print("sent", route, price, email_id)


def handler(event, context):
    # The queue mapping uses a batch size of 1, so a raise retries only the failed message.
    for record in event["Records"]:
        process(record)
