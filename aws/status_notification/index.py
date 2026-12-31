"""flight-status-notification: consumes flight-status-queue and emails the welcome or cancellation message via Resend."""
import html
import json
import os
import urllib.error
import urllib.request
from datetime import datetime

import boto3

import lifecycle

CITIES = {"TPE": "台北", "TYO": "東京", "SEL": "首爾", "LON": "倫敦"}
secrets = boto3.client("secretsmanager", region_name="us-east-1")


def render(message):
    """Return the subject and the paragraphs of the email."""
    origin, destination = message["route"].split("-")
    name = f"{CITIES.get(origin, origin)} → {CITIES.get(destination, destination)}"
    end = datetime.strptime(message["current_period_end"], "%Y-%m-%dT%H:%M:%S%z")
    day = f"{end.astimezone(lifecycle.TAIPEI):%Y/%m/%d}"
    if message["event_type"] == "welcome":
        return f"{name} 訂閱成功", [
            f"你的 {name} 降價通知已經開始。票價達到你的目標價時，我們會寄信給你。",
            f"月費 NT${int(message['amount']):,}，下次扣款日約為 {day}。",
            "你可以隨時在網站上更改目標價或取消訂閱。",
        ]
    if message["event_type"] == "cancel":
        return f"{name} 訂閱已取消", [
            f"你的 {name} 訂閱已取消，之後不會再扣款。",
            f"已付費的期間到 {day} 為止，在那之前票價達標仍會通知你。",
            "想繼續使用的話，到期後可以在網站上重新訂閱。",
        ]
    raise ValueError(f"unknown event_type {message['event_type']}")


def send_email(message):
    secret = json.loads(secrets.get_secret_value(SecretId="flight/resend")["SecretString"])
    subject, paragraphs = render(message)
    link = f"{os.environ['SITE_URL']}/app"
    body = "".join(f'<p style="margin:0 0 14px;font-size:15px;line-height:1.8">{html.escape(p)}</p>' for p in paragraphs)
    request = urllib.request.Request(
        "https://api.resend.com/emails",
        data=json.dumps({
            "from": secret["from"],
            "to": message["email"],
            "subject": subject,
            "text": "\n\n".join([*paragraphs, f"管理訂閱：{link}"]),
            "html": (
                '<div style="max-width:480px;margin:0 auto;padding:28px;background:#e8e2da;color:#2b2422;'
                'font-family:-apple-system,\'Noto Sans TC\',sans-serif">'
                f'<p style="margin:0 0 18px;font-size:22px;font-weight:700;color:#a02c17">{html.escape(subject)}</p>{body}'
                f'<a href="{html.escape(link)}" style="display:inline-block;padding:12px 24px;border-radius:999px;'
                'background:#a02c17;color:#fbf5ec;font-weight:600;text-decoration:none">管理訂閱</a></div>'
            ),
        }).encode(),
        headers={
            "Authorization": f"Bearer {secret['api_key']}",
            "Content-Type": "application/json",
            "User-Agent": "Mozilla/5.0 (compatible; flight-notifier/1.0)",
            # ECPay and SQS can both repeat an event; Resend sends only once per key.
            "Idempotency-Key": f"{message['event_type']}-{message['trade_no']}",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=10) as response:
            print("sent", message["event_type"], message["trade_no"], json.loads(response.read())["id"])
    except urllib.error.HTTPError as error:
        if error.code == 429 or error.code >= 500:
            raise
        print("dropped, Resend rejected the email:", error.code)


def handler(event, context):
    # The queue mapping uses a batch size of 1, so a raise retries only the failed message.
    for record in event["Records"]:
        send_email(json.loads(record["body"]))
