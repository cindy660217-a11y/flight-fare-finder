"""flight-ecpay-result: sends the buyer's browser back to the site after paying.

ECPay returns the browser with a POST, which a static site answers with 405. This is display only:
flight-ecpay-return is what activates the subscription.
"""
import os
import re

import ecpay


def handler(event, context):
    params = ecpay.parse_form(event)
    outcome = "success" if params.get("RtnCode") == "1" else "failed"
    location = f"{os.environ['SITE_URL']}/app?purchase={outcome}"
    route = params.get("CustomField2", "")
    if re.fullmatch(r"[A-Z]{3}-[A-Z]{3}", route):
        location += f"&route={route}"
    return {"statusCode": 302, "headers": {"location": location, "cache-control": "no-store"}, "body": ""}
