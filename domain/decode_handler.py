"""厂商遥测解码。业务写入与关联状态变更共享一个事务。"""

from domain.pulses import PulsesRecord as Model
from runtime.validation import require, shape, check

TABLE = 'pulses'
COMMAND = 'decode'
TITLE = '厂商遥测解码'
INPUTS = {
    'station': 'str',
    'tick': 'int',
    'protocol': 'str',
    'payload': 'dict',
}
OUTPUTS = ['free', 'power', 'queued', 'station_rev', 'usable']


def apply(_u, body):
    shape(body, INPUTS)
    station = check('station', body['station'], str)
    tick = check('tick', body['tick'], int)
    protocol = check('protocol', body['protocol'], str)
    payload = check('payload', body['payload'], dict)
    one = _u.one
    old = _u.one(TABLE, station)
    s = one('stations', station)
    require(s and tick >= 0, 'unknown_station')
    require(not old or old['tick'] < tick, 'old_packet')
    station_rev = s['rev']
    if protocol == 'v1':
        free, power, queued = (payload.get(k) for k in ('vacant', 'kw', 'waiting'))
    elif protocol == 'v2':
        busy, watts, queued = (payload.get(k) for k in ('occupied', 'watts', 'queue'))
        free = s['sockets'] - busy if type(busy) is int else None
        power = watts // 1000 if type(watts) is int else None
    else:
        free = power = queued = None
    usable = all((type(n) is int for n in (free, power, queued)))
    usable = usable and 0 <= free <= s['sockets'] and (0 < power <= s['kw']) and (0 <= queued <= 999)
    if not usable:
        free, power, queued = (0, 0, 0)
    return _u.save(TABLE, {
        'station': station,
        'tick': tick,
        'protocol': protocol,
        'payload': payload,
        'free': free,
        'power': power,
        'queued': queued,
        'station_rev': station_rev,
        'usable': usable,
    })
