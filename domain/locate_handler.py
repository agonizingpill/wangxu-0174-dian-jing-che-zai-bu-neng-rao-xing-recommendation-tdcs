"""沿线站点。业务写入与关联状态变更共享一个事务。"""

from domain.stations import StationsRecord as Model
from runtime.validation import require, shape, check

TABLE = 'stations'
COMMAND = 'locate'
TITLE = '沿线站点'
INPUTS = {
    'station': 'str',
    'corridor': 'str',
    'km': 'int',
    'detour': 'int',
    'plugs': 'list',
    'sockets': 'int',
    'kw': 'int',
    'online': 'bool',
}
OUTPUTS = []


def apply(_u, body):
    shape(body, INPUTS)
    station = check('station', body['station'], str)
    corridor = check('corridor', body['corridor'], str)
    km = check('km', body['km'], int)
    detour = check('detour', body['detour'], int)
    plugs = check('plugs', body['plugs'], list)
    sockets = check('sockets', body['sockets'], int)
    kw = check('kw', body['kw'], int)
    online = check('online', body['online'], bool)

    old = _u.one(TABLE, station)
    require(km >= 0 and detour >= 0, 'bad_mileage')
    require(1 <= sockets <= 500 and 1 <= kw <= 1000, 'bad_rating')
    require(plugs and set(plugs) <= {'CCS', 'GB', 'CHA'}, 'unknown_plug')
    require(not old or old['corridor'] == corridor, 'corridor_change')
    return _u.save(TABLE, {
        'station': station,
        'corridor': corridor,
        'km': km,
        'detour': detour,
        'plugs': plugs,
        'sockets': sockets,
        'kw': kw,
        'online': online,
    })
