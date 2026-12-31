# AWS backend (M1 + M2)

Account resources live in `us-east-1`. Each folder except `shared` is one Lambda (`python3.12`, handler `index.handler`, role `flight-lambda-role`, standard library and boto3 only).

| Folder | Function | Timeout | Environment |
| --- | --- | --- | --- |
| `authorizer` | `flight-authorizer` | 10 s | `SUPABASE_URL`, `SUPABASE_PUBLISHABLE_KEY` |
| `save_subscription` | `flight-save-subscription` | 10 s | `API_URL`, `SITE_URL` |
| `list_subscriptions` | `flight-list-subscriptions` | 10 s | |
| `parser_wrapper` | `flight-parser-wrapper` | 60 s | `CONFIG_BUCKET` |
| `parser` | `flight-parser` | 30 s | `FARE_QUEUE` |
| `fare_notification` | `flight-fare-notification` | 30 s | `NOTIFY_FLOOR_HOURS=24`, `REALERT_PCT=20`, `REALERT_ABS_TWD=2000` |
| `ecpay_return` | `flight-ecpay-return` | 25 s | `STATUS_QUEUE_URL` |
| `ecpay_period` | `flight-ecpay-period` | 25 s | |
| `ecpay_result` | `flight-ecpay-result` | 10 s | `SITE_URL` |
| `cancel_subscription` | `flight-cancel-subscription` | 25 s | `STATUS_QUEUE_URL` |
| `status_notification` | `flight-status-notification` | 30 s | `SITE_URL` |

`shared/ecpay.py` and `shared/lifecycle.py` are zipped next to `index.py` in every function that imports them.

- **API**: HTTP API `flight-api` with `POST /subscribe`, `GET /subscriptions` and `POST /cancel` behind `flight-authorizer`. `POST /ecpay-return`, `POST /ecpay-period` and `ANY /ecpay-result` are called by ECPay without a login; the first two verify the CheckMacValue instead, and the third only redirects the browser. See `docs/subscription-api-auth.md`. CORS allows only the production site and `http://localhost:5173`, so Vercel preview deployments cannot call it.
- **Schedule**: EventBridge rule `flight-price-check`, `rate(30 minutes)`, starts `flight-parser-wrapper`. Pause alerts with `aws events disable-rule --name flight-price-check --region us-east-1`.
- **Queue**: `flight-fare-queue`, visibility timeout 180 s, batch size 1. Messages expire after 1 hour, because a fare older than that is stale and the next run queues it again.
- **Status queue**: `flight-status-queue`, visibility timeout 180 s, batch size 1, read by `flight-status-notification`. Messages carry an `event_type` of `welcome` or `cancel`.
- **Payment**: ECPay recurring credit card, one order per route. The merchant, `env` (`stage` or `prod`) and monthly `amount` are in `flight/ecpay`; a new amount applies to new orders only.
- **Subscription status**: `pending_payment` → `active` → `cancelled` (alerts continue until `current_period_end`) → `expired`. Only `flight-ecpay-return` activates. Rows without a status date from M1 and count as unpaid. `flight-parser` alerts paid rows only, and marks cancelled rows expired when their period is over.
- **By hand**: refunds. Search the `flight-ecpay-return` log for `refund by hand`, which marks a second payment for a route that was already paid.
- **Tables**: `subscriptions` (`email`, `route`) and `notification_history` (`pk` = `email#route`, `sent_at`).
- **Routes**: `flight-routes.json`, uploaded to the `flight-config-<ACCOUNT_ID>` bucket.
- **Permissions**: `iam-policy.json` is the inline policy `flight-data` on `flight-lambda-role`.
- **Secrets**: `flight/travelpayouts`, `flight/resend` and `flight/ecpay` in Secrets Manager. Never commit their values.

Merging to `main` does not deploy these functions. After a change, zip the `index.py` with the shared modules it imports and run `aws lambda update-function-code`.

Tests: `python3 -m unittest discover aws/tests`
