"""SaaS core validation — run inside the API container."""
import sys, asyncio, uuid, json, base64, requests as http
sys.stdout.reconfigure(encoding='utf-8')

BASE = 'http://localhost:8000/api/v1'
passed = 0; failed = 0

def check(name, cond, detail=''):
    global passed, failed
    s = 'PASS' if cond else 'FAIL'
    if cond: passed += 1
    else: failed += 1
    print(f'{s}  {name}' + (f' ({detail})' if detail else ''), flush=True)

from app.services.api_key_service import APIKeyService
from app.services.usage_service import UsageService, PLAN_TOKEN_LIMITS
from app.services.rate_limit_service import RateLimitService, PLAN_RATE_LIMITS
from app.models.subscription import SubscriptionPlan
from app.db.session import async_session_maker
from app.models.business import Business, BusinessPlan
import sqlalchemy as sa

raw_free, hash_free = APIKeyService.generate_api_key()
raw_pro,  hash_pro  = APIKeyService.generate_api_key()
biz_free_id = uuid.uuid4()
biz_pro_id  = uuid.uuid4()

async def seed():
    async with async_session_maker() as db:
        for biz_id, name, plan, api_hash in [
            (biz_free_id, 'FreeBiz', BusinessPlan.free,  hash_free),
            (biz_pro_id,  'ProBiz',  BusinessPlan.pro,   hash_pro),
        ]:
            b = Business(id=biz_id, name=name, plan=plan, api_key=api_hash, settings={})
            db.add(b)
        await db.commit()

asyncio.run(seed())

# Register + login user
email = f'saas_{uuid.uuid4().hex[:6]}@test.com'
http.post(BASE + '/auth/register', json={'email': email, 'password': 'Pass123!'})
r = http.post(BASE + '/auth/login', data={'username': email, 'password': 'Pass123!'})
jwt = r.json()['access_token']
user_id = json.loads(base64.b64decode(jwt.split('.')[1] + '=='))['sub']
hdrs = {'Authorization': f'Bearer {jwt}'}

# ── CHECK 1: missing API key -> 401 ──────────────────────────────────────────
r = http.post(BASE + '/chat/conversations',
    json={'business_id': str(biz_free_id), 'user_id': user_id, 'title': 'T', 'metadata': {}},
    headers=hdrs)
check('missing X-API-Key -> 401', r.status_code == 401, f'got {r.status_code}')

# ── CHECK 2: invalid API key -> 401 ──────────────────────────────────────────
r = http.post(BASE + '/chat/conversations',
    json={'business_id': str(biz_free_id), 'user_id': user_id, 'title': 'T', 'metadata': {}},
    headers={**hdrs, 'X-API-Key': 'sk_live_totallyfake'})
check('invalid X-API-Key -> 401', r.status_code == 401, f'got {r.status_code}')

# ── CHECK 3: valid API key accepted ──────────────────────────────────────────
r = http.post(BASE + '/chat/conversations',
    json={'business_id': str(biz_free_id), 'user_id': user_id, 'title': 'Test', 'metadata': {}},
    headers={**hdrs, 'X-API-Key': raw_free})
check('valid X-API-Key -> 200', r.status_code == 200, f'got {r.status_code} {r.text[:80]}')
conv_free_id = r.json().get('id') if r.status_code == 200 else None

# ── CHECK 4: GET messages also requires API key ───────────────────────────────
if conv_free_id:
    r = http.get(BASE + f'/chat/conversations/{conv_free_id}/messages', headers=hdrs)
    check('GET messages without X-API-Key -> 401', r.status_code == 401, f'got {r.status_code}')

# ── CHECK 5: stream also requires API key ────────────────────────────────────
target = BASE + f'/chat/conversations/{conv_free_id}/stream' if conv_free_id else BASE + '/chat/conversations/x/stream'
r = http.post(target, json={'content': 'hi'}, headers=hdrs)
check('POST stream without X-API-Key -> 401', r.status_code == 401, f'got {r.status_code}')

# ── CHECK 6: plan-stratified rate limits defined ──────────────────────────────
check('FREE < PRO rate limit',
    PLAN_RATE_LIMITS[SubscriptionPlan.free] < PLAN_RATE_LIMITS[SubscriptionPlan.pro],
    f"free={PLAN_RATE_LIMITS[SubscriptionPlan.free]} pro={PLAN_RATE_LIMITS[SubscriptionPlan.pro]}")
check('PRO < ENTERPRISE rate limit',
    PLAN_RATE_LIMITS[SubscriptionPlan.pro] < PLAN_RATE_LIMITS[SubscriptionPlan.enterprise],
    f"pro={PLAN_RATE_LIMITS[SubscriptionPlan.pro]} ent={PLAN_RATE_LIMITS[SubscriptionPlan.enterprise]}")

# ── CHECK 7: exhaust FREE rate limit -> 429 ───────────────────────────────────
async def exhaust_rate():
    limit = PLAN_RATE_LIMITS[SubscriptionPlan.free]
    for _ in range(limit):
        await RateLimitService.check_rate_limit(str(biz_free_id), SubscriptionPlan.free)

asyncio.run(exhaust_rate())

if conv_free_id:
    r = http.post(BASE + f'/chat/conversations/{conv_free_id}/messages',
        json={'content': 'hello'},
        headers={**hdrs, 'X-API-Key': raw_free})
    check('rate limit exceeded -> 429', r.status_code == 429, f'got {r.status_code}')
    check('Retry-After header present', 'retry-after' in r.headers, f"value={r.headers.get('retry-after')}")

# ── CHECK 8: PRO plan not affected by FREE exhaustion ────────────────────────
r = http.post(BASE + '/chat/conversations',
    json={'business_id': str(biz_pro_id), 'user_id': user_id, 'title': 'Pro', 'metadata': {}},
    headers={**hdrs, 'X-API-Key': raw_pro})
check('PRO biz with fresh limit -> 200', r.status_code == 200, f'got {r.status_code}')
conv_pro_id = r.json().get('id') if r.status_code == 200 else None

# ── CHECK 9: token quota check at service level ───────────────────────────────
async def test_quota():
    # PRO should be within quota
    under = await UsageService.check_quota(str(biz_pro_id), SubscriptionPlan.pro)
    # Exhaust FREE token quota
    await UsageService.track_tokens(str(biz_free_id), PLAN_TOKEN_LIMITS[SubscriptionPlan.free])
    over = await UsageService.check_quota(str(biz_free_id), SubscriptionPlan.free)
    return under, over

under, over = asyncio.run(test_quota())
check('PRO biz within daily quota', under is True, f'got {under}')
check('FREE biz over quota after exhaustion', over is False, f'got {over}')

# ── CHECK 10: enforce_saas_limits blocks quota-exceeded at API layer ──────────
async def test_enforce():
    import time, redis.asyncio as aioredis
    from app.services.saas_guard import enforce_saas_limits
    from unittest.mock import MagicMock
    from app.models.business import Business
    from app.core.config import settings

    biz = MagicMock(spec=Business)
    biz.id = biz_free_id
    biz.plan = SubscriptionPlan.free

    req = MagicMock()
    req.state.business = biz

    # Reset rate limit window for this test
    rc = aioredis.from_url(settings.REDIS_URL, decode_responses=True)
    win = int(time.time() // 60)
    await rc.delete(f'rate_limit:{biz_free_id}:{win}')
    await rc.delete(f'rate_limit:{biz_free_id}:{win - 1}')

    from fastapi import HTTPException
    try:
        await enforce_saas_limits(req)
        return 'allowed'
    except HTTPException as e:
        return f'blocked:{e.status_code}:{e.detail}'

result = asyncio.run(test_enforce())
check('quota exhausted -> enforce_saas_limits blocks (429)',
    result.startswith('blocked:429'), f'got: {result}')
check('quota error message correct',
    'quota' in result.lower(), f'got: {result}')

# ── CHECK 11: usage tracking correctness ─────────────────────────────────────
async def test_tracking():
    await UsageService.track_request(str(biz_pro_id))
    await UsageService.track_tokens(str(biz_pro_id), 150)
    usage = await UsageService.get_usage(str(biz_pro_id))
    return usage

usage = asyncio.run(test_tracking())
check('usage: requests_today > 0', usage['requests_today'] > 0, f"requests={usage['requests_today']}")
check('usage: tokens_today == 150', usage['tokens_today'] == 150, f"tokens={usage['tokens_today']}")

# ── CHECK 12: enterprise quota is unlimited ───────────────────────────────────
check('ENTERPRISE quota is unlimited', PLAN_TOKEN_LIMITS[SubscriptionPlan.enterprise] == float('inf'))

# ── CHECK 13: daily token limits are plan-stratified ─────────────────────────
check('FREE < PRO token limit',
    PLAN_TOKEN_LIMITS[SubscriptionPlan.free] < PLAN_TOKEN_LIMITS[SubscriptionPlan.pro],
    f"free={PLAN_TOKEN_LIMITS[SubscriptionPlan.free]} pro={PLAN_TOKEN_LIMITS[SubscriptionPlan.pro]}")

print()
print(f'TOTAL: {passed} PASS / {failed} FAIL')
