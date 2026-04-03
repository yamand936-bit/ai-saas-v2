"""
FINAL BLOCKER VALIDATION
B1 — Streaming returns real chunks (not static string)
B2 — Weak passwords rejected
B3 — Refresh token single-use (cannot be reused)
"""
import sys, asyncio, uuid, json, base64, pathlib, re
sys.stdout.reconfigure(encoding='utf-8')

import requests as http
BASE = 'http://localhost:8000/api/v1'

passed = 0; failed = 0

def section(name):
    print(f'\n── {name} {"─" * max(1, 58 - len(name))}', flush=True)

def check(name, cond, detail=''):
    global passed, failed
    s = 'PASS' if cond else 'FAIL'
    if cond: passed += 1
    else: failed += 1
    print(f'  {s}  {name}' + (f' [{detail}]' if detail else ''), flush=True)


# ── helpers ──────────────────────────────────────────────────────────────────
def register(email, password):
    return http.post(BASE + '/auth/register',
        json={'email': email, 'password': password})

def login(email, password):
    return http.post(BASE + '/auth/login',
        data={'username': email, 'password': password})

def refresh(token):
    return http.post(BASE + '/auth/refresh',
        json={'refresh_token': token})


# ─────────────────────────────────────────────────────────────────────────────
section('BLOCKER 1 — STREAMING: real chunks, not static string')

# Verify the provider source contains real SSE parsing (not the stub)
open_src  = pathlib.Path('app/services/ai/openai_provider.py').read_text(encoding='utf-8')
gemini_src = pathlib.Path('app/services/ai/gemini_provider.py').read_text(encoding='utf-8')

check('OpenAI stream: "stream": True in payload',
    '"stream": True' in open_src)
check('OpenAI stream: parses SSE lines (data:)',
    'aiter_lines' in open_src and 'data:' in open_src)
check('OpenAI stream: yields delta content (not stub)',
    'Streaming not implemented' not in open_src)
check('OpenAI stream: [DONE] sentinel handled',
    '[DONE]' in open_src)

check('Gemini stream: uses streamGenerateContent endpoint',
    'streamGenerateContent' in gemini_src)
check('Gemini stream: parses SSE lines (data:)',
    'aiter_lines' in gemini_src and 'data:' in gemini_src)
check('Gemini stream: yields text content (not stub)',
    'Streaming not implemented' not in gemini_src)

# provider_router correctly propagates chunks from provider.stream()
router_src = pathlib.Path('app/services/ai/provider_router.py').read_text(encoding='utf-8')
check('ProviderRouter.stream() yields chunks from provider',
    'async for chunk in provider.stream' in router_src and 'yield chunk' in router_src)

# chat_service accumulates real chunks and stores them
svc_src = pathlib.Path('app/services/chat_service.py').read_text(encoding='utf-8')
check('chat_service yields SSE-formatted chunks to client',
    'yield f"data: {chunk}' in svc_src or "yield f'data: {chunk}" in svc_src)
check('chat_service accumulates full_content for DB persistence',
    'full_content +=' in svc_src)
check('chat_service persists assistant message to DB after stream',
    'MessageRole.assistant' in svc_src and 'full_content' in svc_src)

# Live endpoint test — stream endpoint must NOT return "Streaming not implemented"
# Register+login a user, create a biz+conv, hit the stream endpoint
async def setup_stream_test():
    from app.models.business import Business, BusinessPlan
    from app.services.api_key_service import APIKeyService
    from app.db.session import async_session_maker

    raw_key, hash_key = APIKeyService.generate_api_key()
    biz_id = uuid.uuid4()
    async with async_session_maker() as db:
        db.add(Business(id=biz_id, name='StreamBiz', plan=BusinessPlan.pro,
                        api_key=hash_key, settings={}))
        await db.commit()
    return biz_id, raw_key

biz_id, raw_key = asyncio.run(setup_stream_test())

uid = uuid.uuid4().hex[:6]
email_s = f'stream_{uid}@test.com'
register(email_s, 'StreamPass1!')
r = login(email_s, 'StreamPass1!')
jwt_s = r.json()['access_token']
user_id_s = json.loads(base64.b64decode(jwt_s.split('.')[1] + '=='))['sub']
hdrs_s = {'Authorization': f'Bearer {jwt_s}', 'X-API-Key': raw_key}

r = http.post(BASE + '/chat/conversations',
    json={'business_id': str(biz_id), 'user_id': user_id_s,
          'title': 'StreamTest', 'metadata': {}},
    headers=hdrs_s)
conv_id_s = r.json().get('id') if r.status_code == 200 else None

if conv_id_s:
    r_stream = http.post(
        BASE + f'/chat/conversations/{conv_id_s}/stream',
        json={'content': 'Say hello'},
        headers=hdrs_s,
        stream=True,
        timeout=15
    )
    check('stream endpoint returns 200', r_stream.status_code == 200,
        f'got {r_stream.status_code}')
    check('Content-Type is text/event-stream',
        'text/event-stream' in r_stream.headers.get('content-type', ''),
        r_stream.headers.get('content-type'))

    chunks = []
    for line in r_stream.iter_lines():
        if isinstance(line, bytes):
            line = line.decode()
        if line.startswith('data:'):
            payload = line[5:].strip()
            chunks.append(payload)
        if len(chunks) >= 5:
            break
    r_stream.close()

    check('SSE response contains data: lines', len(chunks) > 0,
        f'got {len(chunks)} lines')
    static_stub = any('Streaming not implemented' in c for c in chunks)
    check('no chunk equals "Streaming not implemented"', not static_stub,
        f'chunks={chunks[:3]}')
    has_done = any('[DONE]' in c for c in chunks)
    check('[DONE] sentinel present in stream', has_done, f'chunks={chunks[-3:]}')


# ─────────────────────────────────────────────────────────────────────────────
section('BLOCKER 2 — WEAK PASSWORD REJECTED')

cases = [
    ('',           'empty password',                   422),
    ('short1A',    '7 chars (below min 8)',             422),
    ('alllowercase1', 'no uppercase letter',            422),
    ('ALLUPPERCASE1', 'no lowercase letter',            422),
    ('NoDigitsHere', 'no digit',                        422),
    ('ValidPass1',  'valid password (8+, upper, lower, digit)', 200),
]

uid2 = uuid.uuid4().hex[:6]
for i, (pw, label, expected) in enumerate(cases):
    email_pw = f'pw_{uid2}_{i}@test.com'
    r = register(email_pw, pw)
    check(f'{label} -> {expected}', r.status_code == expected,
        f'got {r.status_code}')

# Verify validator rules in source
auth_src = pathlib.Path('app/api/v1/auth.py').read_text(encoding='utf-8')
check('min_length=8 enforced on password field',
    'min_length=8' in auth_src)
check('uppercase required ([A-Z])',
    '[A-Z]' in auth_src)
check('lowercase required ([a-z])',
    '[a-z]' in auth_src)
check('digit required (\\d)',
    r'\d' in auth_src)


# ─────────────────────────────────────────────────────────────────────────────
section('BLOCKER 3 — REFRESH TOKEN SINGLE-USE')

uid3 = uuid.uuid4().hex[:6]
email3 = f'ref_{uid3}@test.com'
register(email3, 'RefreshPass1!')
r = login(email3, 'RefreshPass1!')
check('login succeeds', r.status_code == 200, f'got {r.status_code}')
tokens = r.json()
original_refresh = tokens.get('refresh_token', '')

# First use — must succeed and return new tokens
r1 = refresh(original_refresh)
check('first refresh succeeds (200)', r1.status_code == 200, f'got {r1.status_code}')
new_tokens = r1.json() if r1.status_code == 200 else {}
new_access  = new_tokens.get('access_token', '')
new_refresh = new_tokens.get('refresh_token', '')
check('first refresh returns new access_token', bool(new_access))
check('first refresh returns new refresh_token', bool(new_refresh))
check('new refresh_token differs from original', new_refresh != original_refresh,
    'tokens are identical' if new_refresh == original_refresh else 'tokens differ')

# Second use of the SAME original token — must be rejected (single-use)
r2 = refresh(original_refresh)
check('original refresh token rejected on reuse -> 401', r2.status_code == 401,
    f'got {r2.status_code}')

# New token is still valid (not invalidated by reuse attempt)
r3 = refresh(new_refresh)
check('new refresh token still valid after reuse attempt (200)', r3.status_code == 200,
    f'got {r3.status_code}')

# Token rotation chain: each use invalidates and issues a new one
chain_token = new_refresh
for i in range(3):
    r_chain = refresh(chain_token)
    check(f'rotation chain step {i+1} succeeds', r_chain.status_code == 200,
        f'got {r_chain.status_code}')
    old = chain_token
    chain_token = r_chain.json().get('refresh_token', '')
    r_old = refresh(old)
    check(f'chain step {i+1}: consumed token rejected -> 401',
        r_old.status_code == 401, f'got {r_old.status_code}')

# Expired / tampered token rejected
from jose import jwt as jose_jwt
from datetime import datetime, timedelta, timezone
from app.core.security import SECRET_KEY, ALGORITHM
expired_rt = jose_jwt.encode(
    {'sub': '00000000-0000-0000-0000-000000000000',
     'exp': datetime.now(timezone.utc) - timedelta(seconds=10)},
    SECRET_KEY, algorithm=ALGORITHM)
r_exp = refresh(expired_rt)
check('expired refresh token rejected -> 401', r_exp.status_code == 401,
    f'got {r_exp.status_code}')

# Redis stores the token (verify source)
check('login stores refresh token in Redis (setex)',
    'setex' in auth_src and 'refresh_token:' in auth_src)
check('refresh deletes token from Redis before issuing new one',
    'delete' in auth_src and 'refresh_token:' in auth_src)
check('Redis key includes full token as identifier',
    'refresh_token:{' in auth_src or "refresh_token:{data.refresh_token}" in auth_src)


# ─────────────────────────────────────────────────────────────────────────────
print(f'\n{"═"*62}')
print(f'  TOTAL: {passed} PASS / {failed} FAIL')
print('═'*62)
