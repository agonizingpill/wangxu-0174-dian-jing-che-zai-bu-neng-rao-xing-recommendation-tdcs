from tests import StoreCase
from runtime.commands import run, query


class BusinessCases(StoreCase):
    def test_locate_outcome(self):
        self.before(0)
        result = run(self.path, 'locate', {'station': '东口', 'corridor': 'G2', 'km': 30, 'detour': 1, 'plugs': ['GB'], 'sockets': 8, 'kw': 120, 'online': True})
        for column, expected in {'kw': 120}.items():
            self.assertEqual(expected, result[column])
        self.assertEqual(result, query(self.path, 'stations', '东口'))

    def test_stations_filter(self):
        self.before(1)
        items = query(self.path, 'stations', criteria={'station': '东口'})
        self.assertEqual(1, items['total'])
        self.assertEqual('东口', items['items'][0]['station'])

    def test_locate_idempotent_retry(self):
        self.before(0)
        body = {'station': '东口', 'corridor': 'G2', 'km': 30, 'detour': 1, 'plugs': ['GB'], 'sockets': 8, 'kw': 120, 'online': True}
        result = run(self.path, 'locate', body, token='retry')
        snapshot = self.state()
        self.assertEqual(result, run(self.path, 'locate', body, token='retry'))
        self.assertEqual(snapshot, self.state())

    def test_locate_stale_write(self):
        self.before(1)
        self.denied('locate', {'station': '东口', 'corridor': 'G2', 'km': 30, 'detour': 1, 'plugs': ['GB'], 'sockets': 8, 'kw': 120, 'online': True}, 'outdated', expected=0)

    def test_stations_history(self):
        self.before(len(self.flow))
        latest = query(self.path, 'stations', '东口')
        versions = query(self.path, 'stations', '东口', history=True)
        self.assertEqual(latest, versions[-1]['snapshot'])
        self.assertEqual(list(range(1, latest['rev']+1)), [v['rev'] for v in versions])

    def test_missing_station(self):
        self.before(0)
        body = {'station': '东口', 'corridor': 'G2', 'km': 30, 'detour': 1, 'plugs': ['GB'], 'sockets': 8, 'kw': 120, 'online': True}
        del body['station']
        self.denied('locate', body, 'missing')

    def test_corridor_change_after_1(self):
        self.before(1)
        self.denied('locate', {'station': '东口', 'corridor': 'G3', 'km': 30, 'detour': 1, 'plugs': ['GB'], 'sockets': 8, 'kw': 120, 'online': True}, 'corridor_change')
