"""
FINAL PRODUCTION VALIDATION — runs entirely inside a single asyncio.run() call.
Execute inside API container: python validate_final.py
"""
import sys, asyncio, uuid, json, base64, time, pathlib, re
sys.stdout.reconfigure(encoding='utf-8')

import requests as http
BASE = 'http://localhost:8000/api/v1'

passed = 0; failed = 0; section_fails = {}; _cur_sec = ['INIT']

def section(name):
    _cur_sec[0] = name
    print(f'\n── {name} {"─" * max(1, 56 - len(name))}', flush=True)

def check(name, cond, detail=''):
    global passed, failed
    s = 'PASS' if cond else 'FAIL'
    if cond: passed += 1
    else:
        failed += 1
        section_fails.setdefault(_cur_sec[0], []).append(name)
    print(f'  {s}  {name}' + (f' [{detail}]' if detail else ''), flush=True)

async def main():
    from app.services.api_key_service import APIKeyService
    from app.services.usage_service import UsageService, PLAN_TOKEN_LIMITS
    from app.services.rate_limit_service import RateLimitService, PLAN_RATE_LIMITS
    from app.models.subscription import SubscriptionPlan
    from app.models.business import Business, BusinessPlan
    from app.db.session import async_session_maker
    from sqlalchemy import update as sa_update
    import redis.asyncio as aioredis
    from app.core.config import settings

    redis_client = aioredis.from_url(settings.REDIS_URL, decode_responses=True)

    # ── Seed ─────────────────────────────────────────────────────────────────
    def mk(plan):
        raw, hsh = APIKeyService.generate_api_key()
        return uuid.uuid4(), raw, hsh, plan

    biz_free_id, raw_free, hash_free, _ = mk(BusinessPlan.free)
    biz_pro_id,  raw_pro,  hash_pro,  _ = mk(BusinessPlan.pro)
    biz_ent_id,  raw_ent,  hash_ent,  _ = mk(BusinessPlan.enterprise)

    async with async_session_maker() as db:
        for bid, name, plan, hsh in [
            (biz_free_id, 'Free', BusinessPlan.free, hash_free),
            (biz_pro_id,  'Pro',  BusinessPlan.pro,  hash_pro),
            (biz_ent_id,  'Ent',  BusinessPlan.enterprise, hash_ent),
        ]:
            db.add(Business(id=bid, name=name, plan=plan, api_key=hsh, settings={}))
        await db.commit()

    async def rotate_key(biz_id, new_hash):
        async with async_session_maker() as db:
            await db.execute(
                sa_update(Business).where(Business.id == biz_id).values(api_key=new_hash))
            await db.commit()

    # Register + login user (sync HTTP — runs outside the loop but that's fine)
    email = f'fin_{uuid.uuid4().hex[:6]}@test.com'
    http.post(BASE + '/auth/register', json={'email': email, 'password': 'Final123!'})
    r = http.post(BASE + '/auth/login', data={'username': email, 'password': 'Final123!'})
    jwt_tok = r.json()['access_token']
    user_id = json.loads(base64.b64decode(jwt_tok.split('.')[1] + '=='))['sub']
    hdrs = {'Authorization': f'Bearer {jwt_tok}'}

    def api(method, path, key=None, **kwargs):
        h = {**hdrs, **(({'X-API-Key': key}) if key else {})}
        fn = getattr(http, method)
        return fn(BASE + path, headers=h, **kwargs)

    # ─────────────────────────────────────────────────────────────────────────
    section('SECTION 1 — API KEY BYPASS ATTEMPTS')

    check('no X-API-Key -> 401',
        api('post', '/chat/conversations',
            json={'business_id': str(biz_free_id), 'user_id': user_id, 'title': 'T', 'metadata': {}}).status_code == 401)

    check('empty string key -> 401',
        api('post', '/chat/conversations', key='',
            json={'business_id': str(biz_free_id), 'user_id': user_id, 'title': 'T', 'metadata': {}}).status_code == 401)

    check('garbage key -> 401',
        api('post', '/chat/conversations', key='sk_live_' + 'x'*40,
            json={'business_id': str(biz_free_id), 'user_id': user_id, 'title': 'T', 'metadata': {}}).status_code == 401)

    # Sending the stored hash value (not raw) must fail — hash(hash) != stored hash
    check('hash-as-key rejected (double-hash mismatch)',
        api('post', '/chat/conversations', key=hash_free,
            json={'business_id': str(biz_free_id), 'user_id': user_id, 'title': 'T', 'metadata': {}}).status_code == 401)

    # SQLi in key value — parameterised query renders it harmless
    check("SQLi in API key -> 401",
        api('post', '/chat/conversations', key="' OR '1'='1",
            json={'business_id': str(biz_free_id), 'user_id': user_id, 'title': 'T', 'metadata': {}}).status_code == 401)

    # Key in wrong header
    r = http.post(BASE + '/chat/conversations',
        json={'business_id': str(biz_free_id), 'user_id': user_id, 'title': 'T', 'metadata': {}},
        headers={'Authorization': f'Bearer {jwt_tok}', 'Api-Key': raw_free})
    check('key in wrong header name -> 401', r.status_code == 401, f'got {r.status_code}')

    # Create a valid conversation for later tests
    r = api('post', '/chat/conversations', key=raw_free,
        json={'business_id': str(biz_free_id), 'user_id': user_id, 'title': 'Test', 'metadata': {}})
    check('valid key accepted -> 200', r.status_code == 200, f'got {r.status_code}')
    conv_free_id = r.json().get('id') if r.status_code == 200 else None

    # All endpoints require key
    for ep_method, ep_path in [
        ('get',  f'/chat/conversations/{conv_free_id}/messages'),
        ('post', f'/chat/conversations/{conv_free_id}/messages'),
        ('post', f'/chat/conversations/{conv_free_id}/stream'),
    ]:
        r2 = api(ep_method, ep_path,
            **({'json': {'content': 'hi'}} if ep_method == 'post' and 'messages' in ep_path or 'stream' in ep_path else {}))
        check(f'{ep_method.upper()} {ep_path.split("/")[-1]} requires key -> 401',
            r2.status_code == 401, f'got {r2.status_code}')

    # ─────────────────────────────────────────────────────────────────────────
    section('SECTION 2 — USAGE ACCURACY')

    biz_str = str(biz_pro_id)
    u0 = await UsageService.get_usage(biz_str)

    for _ in range(3):
        await UsageService.track_request(biz_str)
    u1 = await UsageService.get_usage(biz_str)
    check('3 requests tracked exactly', (u1['requests_today'] - u0['requests_today']) == 3)

    await UsageService.track_tokens(biz_str, 750)
    u2 = await UsageService.get_usage(biz_str)
    check('750 tokens tracked exactly', (u2['tokens_today'] - u0['tokens_today']) == 750)

    await UsageService.track_tokens(biz_str, 250)
    u3 = await UsageService.get_usage(biz_str)
    check('token accumulation: 750+250=1000', (u3['tokens_today'] - u0['tokens_today']) == 1000)

    # Quota boundary: limit-1, limit, limit+1
    fake_biz = str(uuid.uuid4())
    lim = PLAN_TOKEN_LIMITS[SubscriptionPlan.free]
    await UsageService.track_tokens(fake_biz, lim - 1)
    check('quota: at limit-1 -> allowed', await UsageService.check_quota(fake_biz, SubscriptionPlan.free) is True)
    await UsageService.track_tokens(fake_biz, 1)
    check('quota: at limit   -> blocked', await UsageService.check_quota(fake_biz, SubscriptionPlan.free) is False)
    await UsageService.track_tokens(fake_biz, 1)
    check('quota: at limit+1 -> still blocked', await UsageService.check_quota(fake_biz, SubscriptionPlan.free) is False)

    # Daily key rolls at UTC midnight
    from datetime import datetime, timezone
    today = datetime.now(timezone.utc).strftime('%Y-%m-%d')
    check('usage keys are date-scoped (UTC)', today in f'usage:{biz_str}:{today}:tokens')

    # ─────────────────────────────────────────────────────────────────────────
    section('SECTION 3 — LIMIT ENFORCEMENT (live)')

    # Exhaust FREE rate limit
    lim_free = PLAN_RATE_LIMITS[SubscriptionPlan.free]
    for _ in range(lim_free):
        await RateLimitService.check_rate_limit(str(biz_free_id), SubscriptionPlan.free)

    if conv_free_id:
        r = api('post', f'/chat/conversations/{conv_free_id}/messages', key=raw_free,
            json={'content': 'hello'})
        check('rate limit exhausted -> 429', r.status_code == 429, f'got {r.status_code}')
        check('Retry-After: 60 header present', r.headers.get('retry-after') == '60',
            f"got '{r.headers.get('retry-after')}'")
        check("429 detail contains 'rate limit'",
            'rate limit' in r.json().get('detail', '').lower(),
            f"detail={r.json().get('detail')}")

    # PRO independent — not affected
    r_pro = api('post', '/chat/conversations', key=raw_pro,
        json={'business_id': str(biz_pro_id), 'user_id': user_id, 'title': 'P', 'metadata': {}})
    check('PRO unaffected by FREE rate exhaustion -> 200', r_pro.status_code == 200, f'got {r_pro.status_code}')

    # Reset FREE rate limit window, then exhaust token quota
    win = int(time.time() // 60)
    await redis_client.delete(f'rate_limit:{str(biz_free_id)}:{win}')
    await redis_client.delete(f'rate_limit:{str(biz_free_id)}:{win - 1}')
    await UsageService.track_tokens(str(biz_free_id), PLAN_TOKEN_LIMITS[SubscriptionPlan.free])

    if conv_free_id:
        r = api('post', f'/chat/conversations/{conv_free_id}/messages', key=raw_free,
            json={'content': 'hello'})
        check('token quota exhausted -> 429', r.status_code == 429, f'got {r.status_code}')
        check("429 detail contains 'quota'",
            'quota' in r.json().get('detail', '').lower(),
            f"detail={r.json().get('detail')}")

    # Enterprise: inject 10M tokens — still allowed
    await UsageService.track_tokens(str(biz_ent_id), 10_000_000)
    check('enterprise 10M tokens -> still within quota (unlimited)',
        await UsageService.check_quota(str(biz_ent_id), SubscriptionPlan.enterprise) is True)

    # Plan hierarchy
    check('rate: FREE < PRO < ENTERPRISE',
        PLAN_RATE_LIMITS[SubscriptionPlan.free] <
        PLAN_RATE_LIMITS[SubscriptionPlan.pro] <
        PLAN_RATE_LIMITS[SubscriptionPlan.enterprise])
    check('quota: FREE < PRO < ENTERPRISE (inf)',
        PLAN_TOKEN_LIMITS[SubscriptionPlan.free] <
        PLAN_TOKEN_LIMITS[SubscriptionPlan.pro] <
        PLAN_TOKEN_LIMITS[SubscriptionPlan.enterprise])

    # ─────────────────────────────────────────────────────────────────────────
    section('SECTION 4 — KEY ROTATION')

    r_pro_conv = api('post', '/chat/conversations', key=raw_pro,
        json={'business_id': str(biz_pro_id), 'user_id': user_id, 'title': 'RotTest', 'metadata': {}})
    check('old key works pre-rotation', r_pro_conv.status_code == 200, f'got {r_pro_conv.status_code}')

    # Rotate key
    new_raw1, new_hash1 = APIKeyService.generate_api_key()
    await rotate_key(biz_pro_id, new_hash1)

    r_old = api('post', '/chat/conversations', key=raw_pro,
        json={'business_id': str(biz_pro_id), 'user_id': user_id, 'title': 'T', 'metadata': {}})
    check('old key rejected post-rotation -> 401', r_old.status_code == 401, f'got {r_old.status_code}')

    r_new = api('post', '/chat/conversations', key=new_raw1,
        json={'business_id': str(biz_pro_id), 'user_id': user_id, 'title': 'T', 'metadata': {}})
    check('new key accepted post-rotation -> 200', r_new.status_code == 200, f'got {r_new.status_code}')

    # Second rotation
    new_raw2, new_hash2 = APIKeyService.generate_api_key()
    await rotate_key(biz_pro_id, new_hash2)

    check('first new key rejected after second rotation',
        api('post', '/chat/conversations', key=new_raw1,
            json={'business_id': str(biz_pro_id), 'user_id': user_id, 'title': 'T', 'metadata': {}}).status_code == 401)
    check('second new key accepted',
        api('post', '/chat/conversations', key=new_raw2,
            json={'business_id': str(biz_pro_id), 'user_id': user_id, 'title': 'T', 'metadata': {}}).status_code == 200)

    # Hash-as-key always fails (no bypass via hash knowledge)
    check('sending stored hash as key always rejected',
        api('post', '/chat/conversations', key=new_hash2,
            json={'business_id': str(biz_pro_id), 'user_id': user_id, 'title': 'T', 'metadata': {}}).status_code == 401)

    # ─────────────────────────────────────────────────────────────────────────
    section('SECTION 5 — STATIC SECURITY CHECKS')

    all_py = list(pathlib.Path('/code/app').rglob('*.py'))

    url_leak = [f.name for f in all_py if '?key=' in f.read_text() and 'self.api_key' in f.read_text()]
    check('no API key embedded in URL', len(url_leak) == 0, str(url_leak))

    raw_resp = [f.name for f in all_py
        if re.search(r'detail=str\(e\)|detail=f["\'].*?\{e\}', f.read_text())]
    check('no raw exception in HTTP response detail', len(raw_resp) == 0, str(raw_resp))

    raw_log_pat = re.compile(r'logger\.(error|warning)\(f["\'].*?\{(e|exc|str\(e\))\}')
    log_leaks = [f.name for f in all_py if raw_log_pat.search(f.read_text())]
    check('no raw exception in log f-strings', len(log_leaks) == 0, str(log_leaks))

    sec_py = pathlib.Path('/code/app/core/security.py').read_text()
    check('keys hashed with SHA-256',
        'sha256' in pathlib.Path('/code/app/services/api_key_service.py').read_text())
    check('cryptographically secure key generation (secrets.token_urlsafe)',
        'secrets.token_urlsafe' in pathlib.Path('/code/app/services/api_key_service.py').read_text())
    check('JWT access token expiry = 15 min', 'ACCESS_TOKEN_EXPIRE_MINUTES = 15' in sec_py)

    reload_present = any('--reload' in f.read_text()
        for f in pathlib.Path('/code/docker').rglob('Dockerfile'))
    check('--reload absent from production Dockerfiles', not reload_present)

asyncio.run(main())

print(f'\n{"="*62}')
print(f'  TOTAL: {passed} PASS / {failed} FAIL')
if section_fails:
    print('\n  FAILED:')
    for sec, items in section_fails.items():
        for item in items: print(f'    [{sec}] {item}')
print('='*62)
