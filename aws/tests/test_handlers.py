"""Run with: python3 -m unittest discover aws/tests  (needs no AWS access; boto3 is replaced by mocks)."""
import importlib.util
import io
import json
import os
import sys
import unittest
import urllib.error
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path
from unittest import mock

for name in ("boto3", "boto3.dynamodb", "boto3.dynamodb.conditions"):
    sys.modules[name] = mock.MagicMock()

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
                self.assertEqual(json.loads(result["body"])["route"], route)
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
            {"Items": [{"email": "below", "target_price": Decimal(9324)}], "LastEvaluatedKey": "x"},
            {"Items": [{"email": "equal", "target_price": Decimal(9325)}]},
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


if __name__ == "__main__":
    unittest.main()
