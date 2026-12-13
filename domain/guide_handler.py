"""充电时延排序。业务写入与关联状态变更共享一个事务。"""
import math
from domain.guides import GuidesRecord as Model
from runtime.validation import require, shape, check

TABLE = 'guides'
COMMAND = 'guide'
TITLE = '充电时延排序'
INPUTS = {
    'guide_id': 'str',
    'journey': 'str',
    'tick': 'int',
}
OUTPUTS = ['choices', 'reserves', 'eta', 'snapshots', 'travel_rev']


def apply(_u, body):
    shape(body, INPUTS)
    guide_id = check('guide_id', body['guide_id'], str)
    journey = check('journey', body['journey'], str)
    tick = check('tick', body['tick'], int)
    one = _u.one
    rows = _u.rows
    old = _u.one(TABLE, guide_id)
    j = one('journeys', journey)
    require(j and tick >= 0, 'unknown_journey')
    require(not old or (old['journey'] == journey and old['tick'] < tick), 'stale_guidance')
    travel_rev = j['rev']
    eta, snapshots, reserves = ({}, {}, [])
    for s in rows('stations'):
        if s['corridor'] != j['corridor'] or not s['online'] or j['plug'] not in s['plugs']:
            continue
        distance = s['km'] - j['km']
        if distance < 0 or distance + s['detour'] > j['reachable']:
            continue
        code = s['station']
        p = one('pulses', code)
        if not p or not p['usable'] or p['station_rev'] != s['rev'] or (not 0 <= tick - p['tick'] <= 5):
            reserves.append(code)
            continue
        wait = math.ceil(max(0, 1 + p['queued'] - p['free']) / s['sockets']) * 25
        cost = distance + 2 * s['detour'] + wait + math.ceil(60 * j['kwh'] / p['power'])
        if cost <= j['budget']:
            eta[code] = cost
            snapshots[code] = [s['rev'], p['rev']]
    choices = sorted(eta, key=lambda x: (eta[x], x))
    return _u.save(TABLE, {
        'guide_id': guide_id,
        'journey': journey,
        'tick': tick,
        'choices': choices,
        'reserves': reserves,
        'eta': eta,
        'snapshots': snapshots,
        'travel_rev': travel_rev,
    })
