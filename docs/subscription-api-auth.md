# 訂閱 API 登入驗證規格

使用者呼叫的每一個 API 都必須驗證 Supabase 登入，而且只能存取自己的資料。

**這份規格優先於 `.claude/skills/` 裡的課程 skill。** 課程的 M1 讓前端直接傳 `email`，API 不驗證登入；本專案不採用那個做法。課程 skill 重新同步時會被覆蓋，所以本專案的規則寫在這裡，不要改寫在 skill 裡。

## 必守規則

1. `POST /subscribe`、`GET /subscriptions`，以及之後新增的任何使用者端點（例如 M2 的結帳、取消訂閱），都要掛上 `flight-authorizer`。
2. `email` 只能取自驗證過的登入身分：`event.requestContext.authorizer.lambda.email`。請求的 body 或 query 若帶有 `email`，一律忽略。
3. Handler 讀不到這個 `email` 時回 `401`，不可改用請求參數。這樣即使某個路由漏掛 authorizer，也不會外洩資料。
4. 驗證服務逾時或出錯時一律拒絕，不放行。
5. Supabase 的 **Confirm email 必須保持開啟**。關閉後，任何人都能用別人的 email 註冊並讀到對方的訂閱。課程 M0 說練習時可以關閉，本專案不要關。
6. 不把 token 寫進 log、網址或 DynamoDB。不使用 service-role key。

不由使用者呼叫的端點是例外，例如 M2 的 ECPay 回呼：它沒有登入身分，改為驗證 CheckMacValue。

## 驗證方式

採用 API Gateway HTTP API 的 Lambda authorizer，由它呼叫 Supabase 的 `GET /auth/v1/user` 確認 token。

- 本專案的 Supabase 以 **ES256** 簽發 token（2026-12-23 查自專案的 [JWKS](https://brizxqlfhrnzgmzedetj.supabase.co/auth/v1/.well-known/jwks.json)）。
- HTTP API 內建的 JWT authorizer [只支援 RSA 類演算法](https://docs.aws.amazon.com/apigateway/latest/developerguide/http-api-jwt-authorizer.html)，因此不能用。
- 在 Lambda 內自行驗證 ES256 需要額外的加密套件，而課程的 Lambda 只用標準函式庫與 boto3。Supabase 文件也[不建議自行實作簽章驗證](https://supabase.com/docs/guides/auth/jwts)。

代價是每次請求會多一次對 Supabase 的呼叫。流量變大後，可改用附 JWT 函式庫的本地驗證。

### `flight-authorizer`

環境變數：`SUPABASE_URL`、`SUPABASE_PUBLISHABLE_KEY`（與前端相同，屬公開值）。Lambda timeout 設 10 秒。

```python
import json, os, urllib.request

DENY = {"isAuthorized": False}


def handler(event, context):
    scheme, _, token = (event.get("headers") or {}).get("authorization", "").partition(" ")
    if scheme.lower() != "bearer" or not token.strip():
        return DENY
    try:
        request = urllib.request.Request(
            os.environ["SUPABASE_URL"].rstrip("/") + "/auth/v1/user",
            headers={
                "apikey": os.environ["SUPABASE_PUBLISHABLE_KEY"],
                "Authorization": "Bearer " + token.strip(),
                "User-Agent": "flight-notifier/1.0",
            },
        )
        with urllib.request.urlopen(request, timeout=5) as response:
            user = json.loads(response.read())
    except Exception as error:
        print("auth check failed:", type(error).__name__, getattr(error, "code", ""))
        return DENY
    if not user.get("id") or not user.get("email") or not user.get("email_confirmed_at"):
        return DENY
    return {"isAuthorized": True, "context": {"sub": user["id"], "email": user["email"].lower()}}
```

### API Gateway 設定

- Authorizer：類型 `REQUEST`、payload format `2.0`、啟用 simple responses、identity source 為 `$request.header.Authorization`、快取 TTL 為 `0`（登出後 token 立即失效）。
- 每個使用者路由設 `AuthorizationType=CUSTOM` 並指定這個 authorizer。
- 允許 API Gateway 呼叫 `flight-authorizer`（`lambda add-permission`）。
- CORS：`AllowHeaders` 為 `authorization,content-type`；`AllowMethods` 為 `GET,POST,OPTIONS`；`AllowOrigins` 只列正式站網址，以及需要時的本機開發網址，不用 `*`。

回應狀態：沒有 `Authorization` 標頭為 `401`；token 無效、過期或已登出為 `403`。

### Handler 與前端

```python
def signed_in_email(event):
    authorizer = event.get("requestContext", {}).get("authorizer", {})
    return (authorizer.get("lambda") or {}).get("email")  # None -> return 401
```

- 前端每次呼叫前以 `supabase.auth.getSession()` 取得 `access_token`，放進 `Authorization: Bearer <token>`，不傳 `email`。
- 收到 `401` 或 `403` 時，請使用者重新登入。

## 對課程 M1 步驟的修改

| 課程內容 | 本專案改為 |
|---|---|
| 步驟 4：handler 接收 `{email, plan_name, target_price}` | 只接收 `{plan_name, target_price}`，`email` 取自登入身分 |
| 步驟 5：CORS `AllowOrigins=*`、只允許 `content-type` | 依上方 CORS 設定 |
| 步驟 6：`GET /subscriptions?email=…` 不驗證 | `GET /subscriptions`，只回傳登入者自己的資料 |
| 驗收 C1：直接呼叫 Lambda，body 帶 `email` | 測試事件改帶 `requestContext.authorizer.lambda.email` |
| 驗收 D1、E1：不帶 token 呼叫 | 不帶 token 應得到 `401`；成功的情況要帶測試帳號的 token |

## 驗收項目

與 `m1-flight-price-checker-checklist` 一起執行。以下任何一項失敗，M1 就不算通過。準備 A、B 兩個測試帳號，各有一筆訂閱。

| # | 測試 | 預期結果 |
|---|---|---|
| S1 | 不帶 token 呼叫 `POST /subscribe` 與 `GET /subscriptions` | 都是 `401`，DynamoDB 沒有新資料 |
| S2 | 帶偽造或竄改過的 token | `403` |
| S3 | A 登入後呼叫 `GET /subscriptions?email=<B>` | 只有 A 的資料，沒有 B 的任何資料 |
| S4 | A 登入後 `POST /subscribe`，body 帶 B 的 `email` | 只寫入 A 的資料，B 的資料不變 |
| S5 | A 登出後重用原本的 token | `403` |
| S6 | 直接呼叫兩個 handler，事件不含登入身分 | 都是 `401` |
| S7 | 列出 API 的所有路由 | 每個使用者路由都是 `CUSTOM` 並掛上 `flight-authorizer` |
| S8 | 查 Supabase `/auth/v1/settings` | `mailer_autoconfirm` 為 `false` |
| S9 | 在正式站登入、訂閱、重新整理 | 訂閱成功並顯示已訂閱，瀏覽器沒有 CORS 錯誤 |
