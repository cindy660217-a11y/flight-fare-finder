# AWS backend (M1)

Account resources live in `us-east-1`. Each folder is one Lambda (`python3.12`, handler `index.handler`, role `flight-lambda-role`, standard library and boto3 only).

| Folder | Function | Timeout | Environment |
| --- | --- | --- | --- |
| `authorizer` | `flight-authorizer` | 10 s | `SUPABASE_URL`, `SUPABASE_PUBLISHABLE_KEY` |
| `save_subscription` | `flight-save-subscription` | 10 s | |
| `list_subscriptions` | `flight-list-subscriptions` | 10 s | |
| `parser_wrapper` | `flight-parser-wrapper` | 60 s | `CONFIG_BUCKET` |
| `parser` | `flight-parser` | 30 s | `FARE_QUEUE` |
| `fare_notification` | `flight-fare-notification` | 30 s | `NOTIFY_FLOOR_HOURS=24`, `REALERT_PCT=20`, `REALERT_ABS_TWD=2000` |

- **API**: HTTP API `flight-api` with `POST /subscribe` and `GET /subscriptions`, both behind `flight-authorizer`. See `docs/subscription-api-auth.md`. CORS allows only the production site and `http://localhost:5173`, so Vercel preview deployments cannot call it.
- **Schedule**: EventBridge rule `flight-price-check`, `rate(30 minutes)`, starts `flight-parser-wrapper`. Pause alerts with `aws events disable-rule --name flight-price-check --region us-east-1`.
- **Queue**: `flight-fare-queue`, visibility timeout 180 s, batch size 1. Messages expire after 1 hour, because a fare older than that is stale and the next run queues it again.
- **Tables**: `subscriptions` (`email`, `route`) and `notification_history` (`pk` = `email#route`, `sent_at`).
- **Routes**: `flight-routes.json`, uploaded to the `flight-config-<ACCOUNT_ID>` bucket.
- **Permissions**: `iam-policy.json` is the inline policy `flight-data` on `flight-lambda-role`.
- **Secrets**: `flight/travelpayouts` and `flight/resend` in Secrets Manager. Never commit their values.

Merging to `main` does not deploy these functions. After a change, zip the `index.py` and run `aws lambda update-function-code`.

Tests: `python3 -m unittest discover aws/tests`
