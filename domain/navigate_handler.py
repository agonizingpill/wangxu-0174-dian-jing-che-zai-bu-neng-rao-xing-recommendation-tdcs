"""导航有效性核对。业务写入与关联状态变更共享一个事务。"""

from domain.directions import DirectionsRecord as Model
from runtime.validation import require, shape, check

TABLE = 'directions'
COMMAND = 'navigate'
TITLE = '导航有效性核对'
INPUTS = {
    'route_id': 'str',
    'guide_id': 'str',
    'station': 'str',
    'tick': 'int',
}
OUTPUTS = ['minutes']


def apply(_u, body):
    shape(body, INPUTS)
    route_id = check('route_id', body['route_id'], str)
    guide_id = check('guide_id', body['guide_id'], str)
    station = check('station', body['station'], str)
    tick = check('tick', body['tick'], int)
    one = _u.one
    old = _u.one(TABLE, route_id)
    require(not old, 'already_started')
    g = one('guides', guide_id)
    require(g and station in g['choices'], 'not_confirmed')
    require(g['travel_rev'] == one('journeys', g['journey'])['rev'], 'car_moved')
    s, p = (one('stations', station), one('pulses', station))
    require(g['snapshots'][station] == [s['rev'], p['rev']], 'refresh_guide')
    require(g['tick'] <= tick <= p['tick'] + 5, 'expired_pulse')
    minutes = g['eta'][station]
    return _u.save(TABLE, {
        'route_id': route_id,
        'guide_id': guide_id,
        'station': station,
        'tick': tick,
        'minutes': minutes,
    })
