"""Opt-in isolated-stack conversation acceptance, preserving a populated V15 database."""
import argparse
import json
import secrets
import subprocess
import time
import uuid
from http.client import HTTPException
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError


def sql(query):
    return subprocess.check_output(['docker', 'exec', 'platera-phase6-final-database-1',
        'psql', '-U', 'platera', '-d', 'platera', '-At', '-c', query], text=True).strip()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('phase', choices=['before', 'after'])
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    private = Path('artifacts/phase6-final/session.json')
    token = ''
    checks = []

    def call(path, data=None, method=None, expected=200, key=None, auth=None):
        headers = {'Content-Type': 'application/json'}
        if auth or token:
            headers['Authorization'] = 'Bearer ' + (auth or token)
        if key:
            headers['Idempotency-Key'] = key
        request = Request('http://127.0.0.1:18099/api/v1' + path,
            data=None if data is None else json.dumps(data).encode(), headers=headers,
            method=method or ('GET' if data is None else 'POST'))
        try:
            response = urlopen(request, timeout=20)
        except HTTPError as error:
            response = error
        with response:
            raw = response.read()
            body = json.loads(raw) if raw else None
            assert response.status == expected, (path, response.status, expected, body)
            return body

    for attempt in range(90):
        try:
            call('/health/ready')
            break
        except (OSError, HTTPException, AssertionError):
            time.sleep(1)
    else:
        raise RuntimeError('Stack did not become ready')

    def register():
        credentials = dict(email='memory-' + secrets.token_hex(8) + '@example.invalid',
                           password=secrets.token_urlsafe(24))
        call('/auth/register', credentials, expected=201)
        return call('/auth/login', credentials)['accessToken']

    counts = lambda: {table: int(sql('SELECT count(*) FROM ' + table))
                     for table in ('app_user', 'listing', 'inventory', 'recipe')}
    if args.phase == 'before':
        token = register()
        assert sql('SELECT max(version::int) FROM flyway_schema_history WHERE version IS NOT NULL') == '15'
        state = dict(token=token, counts=counts())
        private.write_text(json.dumps(state), encoding='utf-8')
        args.out.write_text(json.dumps(dict(phase='V15', counts=state['counts']), indent=2) + '\n')
        print('Populated V15 baseline preserved')
        return
    state = json.loads(private.read_text())
    token = state['token']
    current = counts()
    assert all(current[table] >= count for table, count in state['counts'].items())
    call('/cognitive-preferences')  # Original populated V15 customer still authenticates.
    assert sql("SELECT success FROM flyway_schema_history WHERE version='16'") == 't'
    checks.append('V15 records and authenticated session preserved through V16')
    token = register()
    setting = call('/conversation-memory')
    assert not setting['enabled']
    call('/conversation-memory', dict(enabled=True, expectedVersion=setting['version']), 'PATCH')
    call('/conversation-memory', dict(enabled=True, expectedVersion=setting['version']), 'PATCH', expected=409)
    checks.append('separate default-off consent and stale switch rejection')
    version = call('/conversation-memory')['version']

    def create(text):
        return call('/conversations', dict(text=text, consentVersion=version), expected=201, key=str(uuid.uuid4()))

    def confirm(turn, safety=False):
        view = turn['conversation']
        return call('/conversations/' + view['id'] + '/confirmations',
            dict(proposalId=turn['proposal']['id'], expectedRevision=view['revision'], acceptSafetyChange=safety),
            key=str(uuid.uuid4()))

    def say(view, text):
        return call('/conversations/' + view['id'] + '/turns', dict(text=text, expectedRevision=view['revision']))

    def search(view, status=200, auth=None):
        return call('/recommendations', dict(contractVersion=3, conversationId=view['id'],
                    expectedRevision=view['revision']), expected=status, auth=auth)

    turn = create('RM30 for 2 people')
    assert turn['conversation']['revision'] == 0
    view = confirm(turn)
    recommendation = search(view)
    assert recommendation['outcome'] == 'RECOMMENDED', recommendation
    assert recommendation['results']
    checks.append('confirmed context produces a live recommendation')
    repeated = say(view, 'RM30')
    assert repeated['outcome'] == 'UNCHANGED' and not repeated['conversation']['openRestrictions']
    view = repeated['conversation']
    view = confirm(say(view, 'for four people'))
    assert view['facts']['budget'] == '30.00' and view['facts']['servings'] == 4
    view = confirm(say(view, 'allergic to milk'))
    repeated = say(view, 'allergic to milk')
    assert repeated['outcome'] == 'UNCHANGED' and not repeated['conversation']['openRestrictions']
    view = repeated['conversation']
    assert search(view)['outcome'] == 'NEEDS_CLARIFICATION'
    unsafe = say(view, 'no allergies')
    call('/conversations/' + view['id'] + '/confirmations', dict(proposalId=unsafe['proposal']['id'],
        expectedRevision=unsafe['conversation']['revision'], acceptSafetyChange=False), expected=409, key=str(uuid.uuid4()))
    view = call('/conversations/' + view['id'])
    assert view['facts']['allergies'] == ['milk']
    checks.append('multi-turn updates, unchanged facts and confirmed allergy retraction guard')
    view = confirm(say(view, 'vegan'))
    view = confirm(say(view, 'make it RM40'))
    assert view['facts']['allergies'] == ['milk'] and view['facts']['dietaryRestrictions'] == ['vegan']
    other = register()
    call('/conversation-memory', dict(enabled=True, expectedVersion=0), 'PATCH', auth=other)
    call('/conversations/' + view['id'], expected=404, auth=other)
    search(view, 404, other)
    checks.append('diet and allergy retention, cross-customer read/search isolation')
    fresh = create('RM20 for 2 people')
    assert not fresh['conversation']['facts']['allergies']
    third = create('RM25 for 2 people')
    call('/conversations', dict(text='RM20', consentVersion=version), expected=409, key=str(uuid.uuid4()))
    call('/conversations/' + third['conversation']['id'], method='DELETE', expected=204)
    checks.append('three-context limit, no cross-context allergy inheritance and deletion')
    unclear = say(view, 'skip peanuts')
    assert unclear['conversation']['openRestrictions']
    search(unclear['conversation'], 409)
    checks.append('unresolved restrictions block live search')
    expired_id = fresh['conversation']['id']
    uuid.UUID(expired_id)
    sql("UPDATE conversation SET created_at = created_at - interval '3 hours', "
        "expires_at = expires_at - interval '3 hours' WHERE id='" + expired_id + "'")
    call('/conversations/' + expired_id, expected=404)
    checks.append('expired context refused without existence disclosure')
    setting = call('/conversation-memory')
    call('/conversation-memory', dict(enabled=False, expectedVersion=setting['version']), 'PATCH')
    call('/conversations/' + view['id'], expected=404)
    checks.append('withdrawal atomically deletes retained conversations')
    report = dict(evidence='AUTOMATED_ISOLATED_LIVE_STACK', humanAcceptance=False,
                  migration=16, preservedV15Counts=state['counts'], passed=checks)
    args.out.write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(report, indent=2))


if __name__ == '__main__':
    main()
