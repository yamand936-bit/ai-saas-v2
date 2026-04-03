#!/usr/bin/env python3
"""ULTRA FINAL E2E SYSTEM VALIDATION"""

import json, sys, time, socket, random
import urllib.request, urllib.parse, urllib.error

BASE = "http://localhost:8000/api/v1"
RESULTS = []
FAIL_COUNT = 0


def req(method, path, data=None, headers=None, form=False, timeout=20):
    url = f"{BASE}{path}"
    h = {"Content-Type": "application/json"}
    if headers:
        h.update(headers)
    body = None
    if data is not None:
        if form:
            body = urllib.parse.urlencode(data).encode()
            h["Content-Type"] = "application/x-www-form-urlencoded"
        else:
            body = json.dumps(data).encode()
    r = urllib.request.Request(url, data=body, headers=h, method=method)
    try:
        with urllib.request.urlopen(r, timeout=timeout) as resp:
            return resp.status, json.loads(resp.read())
    except urllib.error.HTTPError as e:
        try:
            return e.code, json.loads(e.read() or b"{}")
        except Exception:
            return e.code, {}
    except Exception as ex:
        return 0, {"error": str(ex)}


def check(name, condition, detail=""):
    global FAIL_COUNT
    if not condition:
        FAIL_COUNT += 1
    icon = "V" if condition else "X"
    msg = f"  [{icon}] {name}"
    if detail:
        msg += f" -- {detail}"
    RESULTS.append(("PASS" if condition else "FAIL", name, detail))
    print(msg)


def section(title):
    print(f"\n{'='*60}")
    print(f"  {title}")
    print("=" * 60)


# ── SECTION 0: Health ──────────────────────────────────────────
section("SECTION 0 -- HEALTH CHECK")
with urllib.request.urlopen("http://localhost:8000/health", timeout=5) as _resp:
    _health = json.loads(_resp.read())
check("API health OK",    _health.get("status") == "ok")
check("DB connected",     _health.get("services", {}).get("db") == "connected")
check("Redis connected",  _health.get("services", {}).get("redis") == "connected")

# ── SECTION 1: Registration ────────────────────────────────────
section("SECTION 1 -- MERCHANT: REGISTRATION")

MERCHANT_EMAIL = f"merchant_{random.randint(10000, 99999)}@test.com"
MERCHANT_PASS  = "SecurePass123!"

s, r = req("POST", "/auth/register", {"email": MERCHANT_EMAIL, "password": MERCHANT_PASS})
check("Merchant registration succeeds (200)", s == 200, f"status={s}")

s2, r2 = req("POST", "/auth/register", {"email": "bad@test.com", "password": "weakpass"})
check("Weak password rejected (422)", s2 == 422, f"status={s2}")

s3, r3 = req("POST", "/auth/register", {"email": MERCHANT_EMAIL, "password": MERCHANT_PASS})
check("Duplicate email rejected (400)", s3 == 400, f"status={s3}")

# ── SECTION 2: Admin Login + JWT ──────────────────────────────
section("SECTION 2 -- ADMIN: LOGIN + JWT")

s, r = req("POST", "/auth/login", {"username": "admin@demo.com", "password": "AdminUser123!"}, form=True)
check("Admin login returns 200",   s == 200, f"status={s}")
check("Access token present",      bool(r.get("access_token")))
check("Refresh token present",     bool(r.get("refresh_token")))

ADMIN_TOKEN   = r.get("access_token", "")
ADMIN_REFRESH = r.get("refresh_token", "")
ADMIN_HEADERS = {"Authorization": f"Bearer {ADMIN_TOKEN}"}

s, r = req("GET", "/auth/me", headers=ADMIN_HEADERS)
check("/auth/me returns 200",      s == 200, f"status={s}")
check("Role is admin",             r.get("role") == "admin", f"role={r.get('role')}")
check("business_id populated",     bool(r.get("business_id")), f"bid={r.get('business_id')}")
ADMIN_BID      = r.get("business_id", "")
ADMIN_USER_ID  = r.get("id", "")

# ── SECTION 3: Token Type Enforcement ─────────────────────────
section("SECTION 3 -- SECURITY: TOKEN TYPE ENFORCEMENT")

s, r = req("POST", "/auth/refresh", {"refresh_token": ADMIN_REFRESH})
check("Refresh returns new tokens (200)", s == 200, f"status={s}")
NEW_ACCESS  = r.get("access_token", ADMIN_TOKEN)
NEW_REFRESH = r.get("refresh_token", "")
check("New access token issued",  bool(NEW_ACCESS))
check("New refresh token issued", bool(NEW_REFRESH))

# Single-use: old refresh must now be invalid
s, r = req("POST", "/auth/refresh", {"refresh_token": ADMIN_REFRESH})
check("Old refresh token rejected (401)", s == 401, f"status={s}")

# Refresh token used as access token must be rejected
s, r = req("GET", "/auth/me", headers={"Authorization": f"Bearer {ADMIN_REFRESH}"})
check("Refresh token rejected as access token (401)", s == 401, f"status={s}")

ADMIN_TOKEN   = NEW_ACCESS
ADMIN_REFRESH = NEW_REFRESH
ADMIN_HEADERS = {"Authorization": f"Bearer {ADMIN_TOKEN}"}

# ── SECTION 4: Admin Business Management ──────────────────────
section("SECTION 4 -- ADMIN: BUSINESS MANAGEMENT")

s, r = req("GET", "/admin/businesses", headers=ADMIN_HEADERS)
check("GET /admin/businesses returns 200",   s == 200, f"status={s}")
check("Returns businesses list",             "businesses" in r)
check("Businesses count > 0",               len(r.get("businesses", [])) > 0)

s, r = req("POST", "/admin/businesses", {"name": "E2E Test Co", "plan": "pro"}, headers=ADMIN_HEADERS)
check("POST /admin/businesses returns 200",  s == 200, f"status={s} err={r}")
check("API key returned",                    bool(r.get("api_key")))
check("Business ID returned",                bool(r.get("id")))
NEW_BIZ_ID  = r.get("id", "")
NEW_API_KEY = r.get("api_key", "")

# Merchant cannot create business
s_m, _m = req("POST", "/auth/login", {"username": MERCHANT_EMAIL, "password": MERCHANT_PASS}, form=True)
MERCHANT_TOKEN   = _m.get("access_token", "")
MERCHANT_HEADERS = {"Authorization": f"Bearer {MERCHANT_TOKEN}"}
s, _ = req("POST", "/admin/businesses", {"name": "Unauthorized", "plan": "free"}, headers=MERCHANT_HEADERS)
check("Non-admin blocked from business creation (403)", s == 403, f"status={s}")

# ── SECTION 5: Admin Metrics ──────────────────────────────────
section("SECTION 5 -- ADMIN: METRICS (NON-HARDCODED)")

s, r = req("GET", "/admin/metrics", headers=ADMIN_HEADERS)
check("GET /admin/metrics returns 200",      s == 200, f"status={s}")
check("total_businesses is int",             isinstance(r.get("total_businesses"), int))
check("active_users is int",                 isinstance(r.get("active_users"), int))
check("tokens_processed is int",             isinstance(r.get("tokens_processed"), int))
check("total_businesses > 0",               r.get("total_businesses", 0) > 0)

# ── SECTION 6: Settings GET + PATCH + Persist ─────────────────
section("SECTION 6 -- SETTINGS: GET + PATCH + RELOAD")

s, r = req("GET", "/business/settings", headers=ADMIN_HEADERS)
check("GET /business/settings returns 200",  s == 200, f"status={s}")
check("settings object present",             "settings" in r)

UNIQUE_PROMPT = f"E2E validated prompt {random.randint(1000, 9999)}"
s, r = req("PATCH", "/business/settings",
           {"system_prompt": UNIQUE_PROMPT, "model": "gpt-4"},
           headers=ADMIN_HEADERS)
check("PATCH /business/settings returns 200", s == 200, f"status={s}")
check("Updated prompt in response",           r.get("settings", {}).get("system_prompt") == UNIQUE_PROMPT)

# Reload and verify persistence
s, r = req("GET", "/business/settings", headers=ADMIN_HEADERS)
check("Prompt persisted after reload",        r.get("settings", {}).get("system_prompt") == UNIQUE_PROMPT)
check("Model persisted after reload",         r.get("settings", {}).get("model") == "gpt-4")

# ── SECTION 7: API Key Rotation ───────────────────────────────
section("SECTION 7 -- API KEY ROTATION")

# First rotation — gives us KEY_A
s, r = req("POST", "/business/api-key/rotate", headers=ADMIN_HEADERS)
check("First key rotation returns 200", s == 200, f"status={s}")
check("New raw key returned",           bool(r.get("api_key")))
KEY_A = r.get("api_key", "")

# Second rotation — gives us KEY_B; KEY_A must now be invalid
s, r = req("POST", "/business/api-key/rotate", headers=ADMIN_HEADERS)
check("Second key rotation returns 200", s == 200, f"status={s}")
KEY_B = r.get("api_key", "")
check("Second key differs from first",   KEY_A != KEY_B)
ROTATED_KEY = KEY_B

# KEY_A (rotated away) must be rejected for chat
if KEY_A:
    s, _ = req("POST", "/chat/conversations",
               {"business_id": ADMIN_BID, "user_id": ADMIN_USER_ID, "title": "key-test"},
               headers={**ADMIN_HEADERS, "X-API-Key": KEY_A})
    check("Rotated-away key rejected (401/403)", s in (401, 403), f"status={s}")

CHAT_HEADERS = {**ADMIN_HEADERS, "X-API-Key": ROTATED_KEY}

# ── SECTION 8: Products CRUD ──────────────────────────────────
section("SECTION 8 -- PRODUCTS CRUD")

s, r = req("GET", "/products", headers=ADMIN_HEADERS)
check("GET /products returns 200",            s == 200, f"status={s}")
check("products key present",                 "products" in r)

s, r = req("POST", "/products",
           {"name": "Widget Pro", "sku": "WGT-001", "price": 49.99, "description": "Top widget"},
           headers=ADMIN_HEADERS)
check("POST /products returns 200",           s == 200, f"status={s}")
PRODUCT_ID = r.get("product", {}).get("id", "")
check("Product ID assigned",                  bool(PRODUCT_ID))

s, r = req("GET", "/products", headers=ADMIN_HEADERS)
ids = [p.get("id") for p in r.get("products", [])]
check("New product appears in list",          PRODUCT_ID in ids)

s, r = req("DELETE", f"/products/{PRODUCT_ID}", headers=ADMIN_HEADERS)
check("DELETE product returns 200",           s == 200, f"status={s}")

s, r = req("GET", "/products", headers=ADMIN_HEADERS)
ids_after = [p.get("id") for p in r.get("products", [])]
check("Product removed after delete",         PRODUCT_ID not in ids_after)

# ── SECTION 9: Chat — Create + Stream ─────────────────────────
section("SECTION 9 -- CHAT: CONVERSATION + STREAMING")

s, r = req("POST", "/chat/conversations",
           {"business_id": ADMIN_BID, "user_id": ADMIN_USER_ID, "title": "E2E Validation"},
           headers=CHAT_HEADERS)
check("Create conversation returns 200",  s == 200, f"status={s} err={r}")
CONV_ID = r.get("id", "")
check("Conversation ID returned",         bool(CONV_ID))

# Async message dispatch
if CONV_ID:
    s, r = req("POST", f"/chat/conversations/{CONV_ID}/messages",
               {"content": "Hello, confirm you are working."},
               headers=CHAT_HEADERS)
    check("POST /messages returns 200",   s == 200, f"status={s} err={r}")

# SSE streaming — raw socket to parse event-stream
if CONV_ID:
    raw_sock = socket.create_connection(("localhost", 8000), timeout=15)
    payload = json.dumps({"content": "What is 2 plus 2?"}).encode()
    http_req = (
        f"POST /api/v1/chat/conversations/{CONV_ID}/stream HTTP/1.1\r\n"
        f"Host: localhost:8000\r\n"
        f"Authorization: Bearer {ADMIN_TOKEN}\r\n"
        f"X-API-Key: {ROTATED_KEY}\r\n"
        f"Content-Type: application/json\r\n"
        f"Content-Length: {len(payload)}\r\n"
        f"Connection: close\r\n\r\n"
    ).encode() + payload
    raw_sock.sendall(http_req)
    buf = b""
    raw_sock.settimeout(15)
    try:
        while True:
            chunk = raw_sock.recv(4096)
            if not chunk:
                break
            buf += chunk
    except socket.timeout:
        pass
    raw_sock.close()

    resp_text  = buf.decode(errors="replace")
    first_line = resp_text.split("\r\n")[0]
    try:
        stream_status = int(first_line.split(" ")[1])
    except Exception:
        stream_status = 0

    body_start = resp_text.find("\r\n\r\n")
    body = resp_text[body_start + 4:] if body_start >= 0 else resp_text
    sse_lines = [l.strip() for l in body.split("\n") if l.strip().startswith("data:")]
    payloads  = [l[len("data:"):].strip() for l in sse_lines]

    has_done    = "[DONE]" in payloads
    has_content = any(p and p != "[DONE]" for p in payloads)
    no_artifact = not any(p.startswith("data:") for p in payloads)

    check("Streaming returns 200",               stream_status == 200, f"HTTP={stream_status}")
    check("SSE [DONE] sentinel present",         has_done,             f"payloads={payloads[:5]}")
    check("SSE content chunks received",         has_content,          f"sample={payloads[:3]}")
    check("No 'data:' prefix artifact in chunks", no_artifact,          f"sample={payloads[:2]}")

# ── SECTION 10: SaaS Limits / Authorization ───────────────────
section("SECTION 10 -- SAAS LIMITS + AUTHORIZATION")

s, r = req("GET", "/usage", headers=ADMIN_HEADERS)
check("GET /usage returns 200",        s == 200, f"status={s}")
check("tokens_today is int",           isinstance(r.get("tokens_today"), int))
check("requests_today is int",         isinstance(r.get("requests_today"), int))
check("plan key present",              "plan" in r)

# Unauthenticated access must be blocked
s, _ = req("GET", "/usage")
check("Unauthenticated /usage blocked (401)", s == 401, f"status={s}")

s, _ = req("GET", "/auth/me")
check("Unauthenticated /auth/me blocked (401)", s == 401, f"status={s}")

# JWT without API key must be blocked from chat
s, _ = req("POST", "/chat/conversations",
           {"business_id": ADMIN_BID, "user_id": ADMIN_USER_ID, "title": "test"},
           headers=ADMIN_HEADERS)
check("Chat without API key blocked (401/403)", s in (401, 403), f"status={s}")

# NEW_API_KEY belongs to E2E Test Co and was never rotated — verify it still works
if NEW_API_KEY and NEW_BIZ_ID:
    s, _ = req("POST", "/chat/conversations",
               {"business_id": NEW_BIZ_ID, "user_id": ADMIN_USER_ID, "title": "test"},
               headers={**ADMIN_HEADERS, "X-API-Key": NEW_API_KEY})
    check("New business API key is accepted (200)", s == 200, f"status={s}")

# ── SECTION 11: Cross-User Isolation ──────────────────────────
section("SECTION 11 -- SECURITY: CROSS-USER ISOLATION")

if CONV_ID and MERCHANT_TOKEN:
    s, _ = req("GET", f"/chat/conversations/{CONV_ID}/messages",
               headers={**MERCHANT_HEADERS, "X-API-Key": ROTATED_KEY})
    check("Merchant blocked from admin conversation (403/404)", s in (403, 404), f"status={s}")

# ── FINAL SUMMARY ─────────────────────────────────────────────
section("FINAL VERDICT")

total  = len(RESULTS)
passed = sum(1 for r in RESULTS if r[0] == "PASS")
failed = sum(1 for r in RESULTS if r[0] == "FAIL")

print(f"\n  Total  : {total}")
print(f"  Passed : {passed}")
print(f"  Failed : {failed}")

if FAIL_COUNT == 0:
    print("\n  [ALL CHECKS PASSED]")
    print("\n  FINAL VERDICT: PASS")
    print("  SYSTEM IS PRODUCTION READY")
else:
    print(f"\n  [{failed} CHECK(S) FAILED]:")
    for status, name, detail in RESULTS:
        if status == "FAIL":
            print(f"    * {name}" + (f" ({detail})" if detail else ""))
    print("\n  FINAL VERDICT: FAIL")

sys.exit(0 if FAIL_COUNT == 0 else 1)
