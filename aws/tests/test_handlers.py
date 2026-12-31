"""Run with: python3 -m unittest discover aws/tests  (needs no AWS access; boto3 is replaced by mocks)."""
import html
import importlib.util
import io
import json
import os
import re
import sys
import unittest
import urllib.error
import urllib.parse
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path
from unittest import mock

for name in ("boto3", "boto3.dynamodb", "boto3.dynamodb.conditions", "botocore", "botocore.exceptions"):
    sys.modules[name] = mock.MagicMock()


class ClientError(Exception):
    def __init__(self, code="ConditionalCheckFailedException"):
        super().__init__(code)
        self.response = {"Error": {"Code": code}}


sys.modules["botocore.exceptions"].ClientError = ClientError
# The shared modules are bundled next to index.py in every deployed function that uses them.
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "shared"))
import ecpay  # noqa: E402
import lifecycle  # noqa: E402

ECPAY = {"merchant_id": "3002607", "hash_key": "pwFHCqoQZGmho4w6", "hash_iv": "EkRm7iFT261dpevs", "env": "stage", "amount": "300"}
ecpay.load_config = lambda: ECPAY

NOW = datetime(2026, 12, 23, tzinfo=timezone.utc)
FARE = {
    "price": 9325, "currency": "TWD", "airline": "LJ",
    "depart_date": "2027-01-12T01:25:00+08:00", "return_date": "2027-01-23T22:40:00+09:00",
}


def load(function):
    path = Path(__file__).resolve().parents[1] / function / "index.py"
    spec = importlib.util.spec_from_file_location(function, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def signed_in(email="a@example.com", **event):
    return {"requestContext": {"authorizer": {"lambda": {"email": email}}}, **event}


class SaveSubscription(unittest.TestCase):
    def setUp(self):
        self.module = load("save_subscription")
        self.module.table = mock.Mock()
        self.row(None)
        patcher = mock.patch.dict(os.environ, {"API_URL": "https://api.example", "SITE_URL": "https://site.example"})
        patcher.start()
        self.addCleanup(patcher.stop)

    def row(self, item):
        self.module.table.get_item.return_value = {"Item": item} if item else {}

    def form(self, result):
        fields = dict(re.findall(r'name="(\w+)" value="([^"]*)"', result["body"]))
        return {name: html.unescape(value) for name, value in fields.items()}

    def test_unpaid_rows_go_to_a_signed_monthly_checkout(self):
        lapsed = {"subscription_status": "cancelled", "current_period_end": "2020-01-01T00:00:00Z"}
        for item in (None, {"target_price": 1}, {"subscription_status": "pending_payment"}, {"subscription_status": "expired"}, lapsed):
            with self.subTest(item=item):
                self.row(item)
                result = self.post({"plan_name": "tokyo", "target_price": 10000})
                self.assertTrue(result["headers"]["content-type"].startswith("text/html"))
                self.assertIn('action="https://payment-stage.ecpay.com.tw/Cashier/AioCheckOut/V5"', result["body"])
                fields = self.form(result)
                self.assertTrue(ecpay.is_authentic(fields, ECPAY))
                expected = {
                    "TotalAmount": "300", "PeriodAmount": "300", "PeriodType": "M", "Frequency": "1", "ExecTimes": "999",
                    "CustomField1": "a@example.com", "CustomField2": "TPE-TYO", "CustomField3": "",
                    "ReturnURL": "https://api.example/ecpay-return", "OrderResultURL": "https://api.example/ecpay-result",
                }
                self.assertEqual({name: fields[name] for name in expected}, expected)
                self.assertRegex(fields["MerchantTradeNo"], r"^[A-Za-z0-9]{1,20}$")
                values = self.module.table.update_item.call_args.kwargs["ExpressionAttributeValues"]
                self.assertEqual(values[":pending"], "pending_payment")
                self.assertEqual(values[":trade"], fields["MerchantTradeNo"])

    def test_paid_rows_only_change_the_target(self):
        for item in ({"subscription_status": "active"}, {"subscription_status": "cancelled", "current_period_end": "2999-01-01T00:00:00Z"}):
            with self.subTest(item=item):
                self.row(item)
                result = self.post({"plan_name": "tokyo", "target_price": 9000})
                self.assertEqual(json.loads(result["body"])["target_price"], 9000)
                self.assertEqual(
                    self.module.table.update_item.call_args.kwargs["UpdateExpression"],
                    "SET target_price = :target, updated_at = :now",
                )

    def test_a_payment_that_lands_meanwhile_is_not_undone(self):
        self.module.table.update_item.side_effect = ClientError()
        self.assertEqual(self.post({"plan_name": "tokyo", "target_price": 9000})["statusCode"], 409)

    def test_a_long_email_survives_the_custom_fields(self):
        email = "x" * 110 + "@example.com"
        result = self.module.handler(signed_in(email, body='{"plan_name": "tokyo", "target_price": 1}'), None)
        fields = self.form(result)
        self.assertEqual(fields["CustomField1"] + fields["CustomField3"] + fields["CustomField4"], email)

    def post(self, body):
        return self.module.handler(signed_in(body=json.dumps(body)), None)

    def test_requires_login_even_with_an_email_in_the_body(self):
        event = {"body": json.dumps({"email": "b@example.com", "plan_name": "tokyo", "target_price": 1})}
        self.assertEqual(self.module.handler(event, None)["statusCode"], 401)
        self.module.table.update_item.assert_not_called()

    def test_writes_only_to_the_signed_in_user(self):
        result = self.post({"email": "b@example.com", "plan_name": "tokyo", "target_price": 10000})
        self.assertEqual(result["statusCode"], 200)
        call = self.module.table.update_item.call_args.kwargs
        self.assertEqual(call["Key"], {"email": "a@example.com", "route": "TPE-TYO"})
        self.assertEqual(call["ExpressionAttributeValues"][":target"], Decimal(10000))

    def test_every_configured_route_can_be_subscribed_and_named_in_the_email(self):
        cities = load("fare_notification").CITIES
        routes = json.loads((Path(__file__).resolve().parents[1] / "flight-routes.json").read_text())
        for item in routes:
            with self.subTest(plan=item["plan"]):
                result = self.post({"plan_name": item["plan"], "target_price": 25000})
                route = f"{item['origin']}-{item['destination']}"
                self.assertEqual(self.form(result)["CustomField2"], route)
                self.assertIn(item["destination"], cities)

    def test_rejects_bad_input(self):
        for body in (
            [], {}, {"plan_name": "paris", "target_price": 1}, {"plan_name": ["tokyo"], "target_price": 1},
            *({"plan_name": "tokyo", "target_price": bad} for bad in (0, -5, "9000", True, 1.5, None, 10**9)),
        ):
            with self.subTest(body=body):
                self.assertEqual(self.post(body)["statusCode"], 400)
        self.module.table.update_item.assert_not_called()


class ListSubscriptions(unittest.TestCase):
    def test_requires_login_even_with_an_email_in_the_query(self):
        module = load("list_subscriptions")
        module.table = mock.Mock()
        event = {"queryStringParameters": {"email": "b@example.com"}}
        self.assertEqual(module.handler(event, None)["statusCode"], 401)
        module.table.query.assert_not_called()

    def test_reports_status_price_and_test_mode(self):
        module = load("list_subscriptions")
        module.table = mock.Mock()
        base = {"plan_name": "tokyo", "route": "TPE-TYO", "target_price": Decimal(1), "currency": "TWD", "updated_at": "t"}
        module.table.query.return_value = {"Items": [
            base,
            {**base, "subscription_status": "active", "current_period_end": "2999-01-01T00:00:00Z"},
            {**base, "subscription_status": "cancelled", "current_period_end": "2020-01-01T00:00:00Z"},
        ]}
        body = json.loads(module.handler(signed_in(), None)["body"])
        self.assertEqual((body["monthly_price"], body["test_mode"]), (300, True))
        self.assertEqual([s["subscription_status"] for s in body["subscriptions"]], ["pending_payment", "active", "expired"])


class Authorizer(unittest.TestCase):
    def setUp(self):
        self.module = load("authorizer")
        environment = {"SUPABASE_URL": "https://auth.example", "SUPABASE_PUBLISHABLE_KEY": "public"}
        patcher = mock.patch.dict(os.environ, environment)
        patcher.start()
        self.addCleanup(patcher.stop)

    def check(self, header="Bearer token", **response):
        with mock.patch.object(self.module.urllib.request, "urlopen", **response):
            return self.module.handler({"headers": {"authorization": header}}, None)

    def test_allows_a_confirmed_user(self):
        user = {"id": "1", "email": "A@Example.com", "email_confirmed_at": "2026-12-23"}
        result = self.check(return_value=io.BytesIO(json.dumps(user).encode()))
        self.assertTrue(result["isAuthorized"])
        self.assertEqual(result["context"]["email"], "a@example.com")

    def test_denies_everything_else(self):
        unconfirmed = json.dumps({"id": "1", "email": "a@example.com"}).encode()
        self.assertFalse(self.check(return_value=io.BytesIO(unconfirmed))["isAuthorized"])
        self.assertFalse(self.check(side_effect=TimeoutError)["isAuthorized"])
        self.assertFalse(self.check(header="Basic token")["isAuthorized"])


class Parser(unittest.TestCase):
    def setUp(self):
        self.module = load("parser")
        self.module.secrets = mock.Mock()
        self.module.secrets.get_secret_value.return_value = {"SecretString": '{"token": "t"}'}
        self.module.sqs = mock.MagicMock()
        self.module.table = mock.Mock()
        self.module.table.scan.side_effect = [
            {"Items": [{"email": "below", "target_price": Decimal(9324), "subscription_status": "active"}], "LastEvaluatedKey": "x"},
            {"Items": [{"email": "equal", "target_price": Decimal(9325), "subscription_status": "active"}]},
        ]

    def run_with(self, *fares):
        event = {"origin": "TPE", "destination": "TYO", "route": "TPE-TYO"}
        with mock.patch.object(self.module, "fetch_cheapest", side_effect=fares), \
                mock.patch.dict(os.environ, {"FARE_QUEUE": "q"}):
            result = self.module.handler(event, None)
        return result, [json.loads(c.kwargs["MessageBody"]) for c in self.module.sqs.send_message.call_args_list]

    def test_queues_only_met_targets_across_pages(self):
        _, messages = self.run_with(FARE, {**FARE, "price": 298, "currency": "USD"})
        self.assertEqual([m["email"] for m in messages], ["equal"])
        self.assertEqual(messages[0]["cheapest_usd"]["price"], 298)

    def test_only_paid_time_gets_alerts_and_lapsed_rows_expire(self):
        def row(email, **fields):
            return {"email": email, "route": "TPE-TYO", "target_price": Decimal(99999), **fields}
        self.module.table.scan.side_effect = [{"Items": [
            row("legacy"),
            row("unpaid", subscription_status="pending_payment"),
            row("expired", subscription_status="expired"),
            row("active", subscription_status="active"),
            row("grace", subscription_status="cancelled", current_period_end="2999-01-01T00:00:00Z"),
            row("lapsed", subscription_status="cancelled", current_period_end="2020-01-01T00:00:00Z"),
        ]}]
        _, messages = self.run_with(FARE, None)
        self.assertEqual([m["email"] for m in messages], ["active", "grace"])
        self.module.table.update_item.assert_called_once()
        self.assertEqual(self.module.table.update_item.call_args.kwargs["Key"]["email"], "lapsed")

    def test_usd_failure_still_queues_twd(self):
        _, messages = self.run_with(FARE, None)
        self.assertEqual(len(messages), 1)
        self.assertNotIn("cheapest_usd", messages[0])

    def test_no_twd_fare_skips_the_route(self):
        result, messages = self.run_with(None)
        self.assertEqual((result["matched"], messages), (0, []))

    def test_next_month_rolls_over_the_year(self):
        self.assertEqual(self.module.next_month(datetime(2026, 12, 23)), "2027-01")
        self.assertEqual(self.module.next_month(datetime(2027, 1, 31)), "2027-02")


class FareNotification(unittest.TestCase):
    def setUp(self):
        self.module = load("fare_notification")
        self.module.secrets = mock.Mock()
        self.module.secrets.get_secret_value.return_value = {"SecretString": '{"api_key": "k", "from": "f"}'}
        self.module.history = mock.Mock()
        self.module.history.query.return_value = {"Items": []}
        environment = {"NOTIFY_FLOOR_HOURS": "24", "REALERT_PCT": "20", "REALERT_ABS_TWD": "2000"}
        patcher = mock.patch.dict(os.environ, environment)
        patcher.start()
        self.addCleanup(patcher.stop)

    def last(self, price, hours):
        return {"price": Decimal(price), "sent_at": (NOW - timedelta(hours=hours)).isoformat()}

    def test_dedup_rules(self):
        send = self.module.should_send
        self.assertTrue(send(None, 9000, NOW))
        self.assertTrue(send(self.last(9000, 24), 9000, NOW))
        self.assertFalse(send(self.last(9000, 1), 9000, NOW))
        self.assertFalse(send(self.last(9000, 1), 7201, NOW))
        self.assertTrue(send(self.last(9000, 1), 7200, NOW))    # 20% lower
        self.assertFalse(send(self.last(20000, 1), 18001, NOW))
        self.assertTrue(send(self.last(20000, 1), 18000, NOW))  # NT$2,000 lower

    def deliver(self, **response):
        body = {"email": "a@example.com", "route": "TPE-TYO", "target_price": 12000, "cheapest": FARE}
        event = {"Records": [{"messageId": "m1", "body": json.dumps(body)}]}
        with mock.patch.object(self.module.urllib.request, "urlopen", **response) as urlopen:
            self.module.handler(event, None)
        return urlopen

    def error(self, code):
        return urllib.error.HTTPError("https://api.resend.com", code, "", {}, None)

    def test_records_history_after_sending(self):
        self.deliver(return_value=io.BytesIO(b'{"id": "e1"}'))
        self.assertEqual(self.module.history.put_item.call_args.kwargs["Item"]["price"], Decimal(9325))

    def test_permanent_failure_is_dropped_without_history(self):
        self.deliver(side_effect=self.error(403))
        self.module.history.put_item.assert_not_called()

    def test_temporary_failure_is_retried(self):
        for code in (429, 500):
            with self.subTest(code=code), self.assertRaises(urllib.error.HTTPError):
                self.deliver(side_effect=self.error(code))
        self.module.history.put_item.assert_not_called()

    def test_recent_alert_is_not_repeated(self):
        recent = {"price": Decimal(9325), "sent_at": datetime.now(timezone.utc).isoformat()}
        self.module.history.query.return_value = {"Items": [recent]}
        self.deliver().assert_not_called()

    def test_email_content(self):
        self.assertEqual(self.module.subject("TPE-TYO", FARE), "✈️ 台北 → 東京 降價通知！NT$9,325 已達標")
        link = "https://www.aviasales.com/search/TPE1201TYO23011?currency=twd"
        for render in (self.module.render_html, self.module.render_text):
            with_usd = render("TPE-TYO", FARE, 12000, 298)
            for text in ("NT$9,325", "約 US$298", "NT$12,000", "立即訂購", link):
                self.assertIn(text, with_usd)
            self.assertNotIn("US$", render("TPE-TYO", FARE, 12000))


class CheckMacValue(unittest.TestCase):
    def test_official_vectors(self):
        """From test-vectors/checkmacvalue.json in ECPay's API skill."""
        base = {"MerchantID": "3002607"}
        for params, expected in (
            ({**base, "MerchantTradeNo": "Test1234567890", "MerchantTradeDate": "2025/01/01 12:00:00", "PaymentType": "aio",
              "TotalAmount": "100", "TradeDesc": "測試", "ItemName": "測試商品", "ReturnURL": "https://example.com/notify",
              "ChoosePayment": "ALL", "EncryptType": "1"}, "291CBA324D31FB5A4BBBFDF2CFE5D32598524753AFD4959C3BF590C5B2F57FB2"),
            ({**base, "ItemName": "Tom's Shop", "TotalAmount": "100"}, "CF0A3D4901D99459D8641516EC57210700E8A5C9AB26B1D021301E9CB93EF78D"),
            ({**base, "ItemName": "Test~Product", "TotalAmount": "200"}, "CEEAE01D2F9A8E74D4AC0DCE7735B046D73F35A5EC99558A31A2EE03159DA1C9"),
            ({**base, "ItemName": "My Test Product", "TotalAmount": "300"}, "7712A5E6EDC3B57086063C88568084C66CE882A21D40E74DE5ACA3B478C6F316"),
        ):
            with self.subTest(params=params):
                self.assertEqual(ecpay.check_mac_value(params, ECPAY), expected)


class Lifecycle(unittest.TestCase):
    def test_paid_until_is_the_next_billing_day(self):
        self.assertEqual(lifecycle.paid_until("2026/12/31 16:00:00"), "2027-01-31T08:00:00Z")
        self.assertEqual(lifecycle.paid_until("2027/01/31 16:00:00"), "2027-02-28T08:00:00Z")


def callback(**changes):
    params = {
        "MerchantID": "3002607", "MerchantTradeNo": "FP1", "RtnCode": "1", "RtnMsg": "ok", "TradeAmt": "300",
        "PaymentDate": "2026/12/31 16:00:00", "CustomField1": "a@example.com", "CustomField2": "TPE-TYO",
        "CustomField3": "", "CustomField4": "", **changes,
    }
    return {"body": urllib.parse.urlencode(ecpay.sign(params, ECPAY))}


class FirstCharge(unittest.TestCase):
    def setUp(self):
        self.module = load("ecpay_return")
        self.module.table, self.module.sqs = mock.Mock(), mock.Mock()
        self.row({"subscription_status": "pending_payment", "merchant_trade_no": "FP1"})
        for patcher in (mock.patch.dict(os.environ, {"STATUS_QUEUE_URL": "q"}), mock.patch.object(ecpay, "stop_renewals")):
            patcher.start()
            self.addCleanup(patcher.stop)

    def row(self, item):
        self.module.table.get_item.return_value = {"Item": item} if item else {}

    def test_activates_and_queues_the_welcome_email(self):
        self.assertEqual(self.module.handler(callback(), None), ecpay.reply("1|OK"))
        call = self.module.table.update_item.call_args.kwargs
        self.assertEqual(call["Key"], {"email": "a@example.com", "route": "TPE-TYO"})
        self.assertEqual(call["ExpressionAttributeValues"][":active"], "active")
        self.assertEqual(call["ExpressionAttributeValues"][":end"], "2027-01-31T08:00:00Z")
        self.assertEqual(json.loads(self.module.sqs.send_message.call_args.kwargs["MessageBody"])["event_type"], "welcome")

    def test_forged_simulated_and_failed_results_never_activate(self):
        forged = {"body": callback()["body"].replace("TPE-TYO", "TPE-LON")}
        other_shop = callback(MerchantID="1")
        for event, body in (
            (forged, "0|CheckMacValueInvalid"), (other_shop, "0|CheckMacValueInvalid"), ({}, "0|CheckMacValueInvalid"),
            (callback(SimulatePaid="1"), "1|OK"), (callback(RtnCode="10100058"), "1|OK"),
        ):
            with self.subTest(event=event):
                self.assertEqual(self.module.handler(event, None)["body"], body)
        self.module.table.update_item.assert_not_called()
        self.module.sqs.send_message.assert_not_called()

    def test_an_old_result_cannot_reactivate(self):
        self.row({"subscription_status": "expired", "active_trade_no": "FP1", "used_trade_nos": {"FP1"}})
        self.assertEqual(self.module.handler(callback(), None)["body"], "1|OK")
        self.module.table.update_item.assert_not_called()
        self.module.sqs.send_message.assert_not_called()

    def test_a_second_order_for_a_paid_row_stops_renewing(self):
        self.row({"subscription_status": "active", "active_trade_no": "FP0", "used_trade_nos": {"FP0"}})
        self.assertEqual(self.module.handler(callback(), None)["body"], "1|OK")
        ecpay.stop_renewals.assert_called_once_with("FP1", ECPAY)
        self.module.table.update_item.assert_not_called()

    def test_unknown_subscription_is_refused(self):
        self.row(None)
        self.assertEqual(self.module.handler(callback(), None)["statusCode"], 400)


class Renewal(unittest.TestCase):
    def setUp(self):
        self.module = load("ecpay_period")
        self.module.table = mock.Mock()

    def run_with(self, ended=False, **changes):
        with mock.patch.object(ecpay, "has_ended", return_value=ended):
            return self.module.handler(callback(ProcessDate="2027/01/31 16:00:00", **changes), None)

    def test_success_extends_the_paid_period(self):
        self.assertEqual(self.run_with()["body"], "1|OK")
        call = self.module.table.update_item.call_args.kwargs
        self.assertEqual(call["ExpressionAttributeValues"], {":trade": "FP1", ":end": "2027-02-28T08:00:00Z"})

    def test_a_repeat_or_an_old_order_is_acknowledged(self):
        self.module.table.update_item.side_effect = ClientError()
        self.assertEqual(self.run_with()["body"], "1|OK")

    def test_one_failure_does_not_expire_but_the_end_of_the_order_does(self):
        self.run_with(RtnCode="0")
        self.module.table.update_item.assert_not_called()
        self.run_with(RtnCode="0", ended=True)
        self.assertEqual(self.module.table.update_item.call_args.kwargs["ExpressionAttributeValues"][":expired"], "expired")

    def test_forged_and_simulated_results_change_nothing(self):
        self.assertEqual(self.module.handler({"body": "RtnCode=1"}, None)["statusCode"], 400)
        self.assertEqual(self.run_with(SimulatePaid="1")["body"], "1|OK")
        self.module.table.update_item.assert_not_called()


class ReturnToSite(unittest.TestCase):
    def test_redirects_the_browser(self):
        module = load("ecpay_result")
        with mock.patch.dict(os.environ, {"SITE_URL": "https://site.example"}):
            paid = module.handler(callback(), None)
            failed = module.handler({"body": "RtnCode=0&CustomField2=%26x%3D1"}, None)
        self.assertEqual((paid["statusCode"], paid["headers"]["location"]),
                         (302, "https://site.example/app?purchase=success&route=TPE-TYO"))
        self.assertEqual(failed["headers"]["location"], "https://site.example/app?purchase=failed")


class Cancel(unittest.TestCase):
    def setUp(self):
        self.module = load("cancel_subscription")
        self.module.table, self.module.sqs = mock.Mock(), mock.Mock()
        self.module.table.get_item.return_value = {"Item": {
            "subscription_status": "active", "active_trade_no": "FP1", "current_period_end": "2027-01-31T08:00:00Z",
        }}
        patcher = mock.patch.dict(os.environ, {"STATUS_QUEUE_URL": "q"})
        patcher.start()
        self.addCleanup(patcher.stop)

    def cancel(self, event=None, code="1"):
        answer = io.BytesIO(f"RtnCode={code}&RtnMsg=x".encode())
        with mock.patch.object(ecpay.urllib.request, "urlopen", return_value=answer):
            return self.module.handler(event or signed_in(body='{"route": "TPE-TYO", "email": "b@example.com"}'), None)

    def test_requires_login(self):
        self.assertEqual(self.cancel({"body": '{"route": "TPE-TYO", "email": "b@example.com"}'})["statusCode"], 401)
        self.module.table.get_item.assert_not_called()

    def test_keeps_the_paid_period(self):
        for code in ("1", "90100149", "90100150"):
            with self.subTest(code=code):
                body = json.loads(self.cancel(code=code)["body"])
                self.assertEqual((body["subscription_status"], body["current_period_end"]), ("cancelled", "2027-01-31T08:00:00Z"))
        self.assertEqual(self.module.table.update_item.call_args.kwargs["Key"]["email"], "a@example.com")
        self.assertEqual(json.loads(self.module.sqs.send_message.call_args.kwargs["MessageBody"])["event_type"], "cancel")

    def test_stays_active_when_ecpay_refuses(self):
        self.assertEqual(self.cancel(code="10200095")["statusCode"], 502)
        self.module.table.update_item.assert_not_called()

    def test_only_active_rows_can_be_cancelled(self):
        self.module.table.get_item.return_value = {"Item": {"subscription_status": "pending_payment"}}
        self.assertEqual(self.cancel()["statusCode"], 409)


class StatusNotification(unittest.TestCase):
    def test_welcome_and_cancel_emails(self):
        module = load("status_notification")
        message = {"route": "TPE-LON", "amount": "300", "current_period_end": "2027-01-31T08:00:00Z"}
        subject, text = module.render({**message, "event_type": "welcome"})
        self.assertEqual(subject, "台北 → 倫敦 訂閱成功")
        self.assertIn("NT$300，下次扣款日約為 2027/01/31", " ".join(text))
        subject, text = module.render({**message, "event_type": "cancel"})
        self.assertEqual(subject, "台北 → 倫敦 訂閱已取消")
        self.assertIn("2027/01/31", " ".join(text))


if __name__ == "__main__":
    unittest.main()
