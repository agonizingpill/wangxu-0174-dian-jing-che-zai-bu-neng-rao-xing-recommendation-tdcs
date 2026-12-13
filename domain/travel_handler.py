"""车辆补能需求。业务写入与关联状态变更共享一个事务。"""

from domain.journeys import JourneysRecord as Model
from runtime.validation import require, shape, check

TABLE = 'journeys'
COMMAND = 'travel'
TITLE = '车辆补能需求'
INPUTS = {
    'journey': 'str',
    'corridor': 'str',
    'km': 'int',
    'reachable': 'int',
    'plug': 'str',
    'kwh': 'int',
    'budget': 'int',
}
OUTPUTS = []


def apply(_u, body):
    shape(body, INPUTS)
    journey = check('journey', body['journey'], str)
    corridor = check('corridor', body['corridor'], str)
    km = check('km', body['km'], int)
    reachable = check('reachable', body['reachable'], int)
    plug = check('plug', body['plug'], str)
    kwh = check('kwh', body['kwh'], int)
    budget = check('budget', body['budget'], int)

    old = _u.one(TABLE, journey)
    require(km >= 0 and reachable > 0 and (budget > 0), 'invalid_range')
    require(plug in ('GB', 'CCS', 'CHA') and 1 <= kwh <= 200, 'invalid_car')
    if old:
        require(corridor == old['corridor'] and km >= old['km'], 'route_reversed')
    return _u.save(TABLE, {
        'journey': journey,
        'corridor': corridor,
        'km': km,
        'reachable': reachable,
        'plug': plug,
        'kwh': kwh,
        'budget': budget,
    })
