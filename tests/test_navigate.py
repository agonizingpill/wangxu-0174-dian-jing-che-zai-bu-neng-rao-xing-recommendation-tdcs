from tests import StoreCase
from runtime.commands import run, query


class BusinessCases(StoreCase):
    def test_navigate_outcome(self):
        self.before(4)
        result = run(self.path, 'navigate', {'route_id': 'R', 'guide_id': 'H', 'station': '东口', 'tick': 12})
        for column, expected in {'minutes': 42}.items():
            self.assertEqual(expected, result[column])
        self.assertEqual(result, query(self.path, 'directions', 'R'))

    def test_directions_filter(self):
        self.before(5)
        items = query(self.path, 'directions', criteria={'route_id': 'R'})
        self.assertEqual(1, items['total'])
        self.assertEqual('R', items['items'][0]['route_id'])

    def test_navigate_idempotent_retry(self):
        self.before(4)
        body = {'route_id': 'R', 'guide_id': 'H', 'station': '东口', 'tick': 12}
        result = run(self.path, 'navigate', body, token='retry')
        snapshot = self.state()
        self.assertEqual(result, run(self.path, 'navigate', body, token='retry'))
        self.assertEqual(snapshot, self.state())

    def test_navigate_stale_write(self):
        self.before(5)
        self.denied('navigate', {'route_id': 'R', 'guide_id': 'H', 'station': '东口', 'tick': 12}, 'outdated', expected=0)

    def test_directions_history(self):
        self.before(len(self.flow))
        latest = query(self.path, 'directions', 'R')
        versions = query(self.path, 'directions', 'R', history=True)
        self.assertEqual(latest, versions[-1]['snapshot'])
        self.assertEqual(list(range(1, latest['rev']+1)), [v['rev'] for v in versions])

    def test_missing_route_id(self):
        self.before(4)
        body = {'route_id': 'R', 'guide_id': 'H', 'station': '东口', 'tick': 12}
        del body['route_id']
        self.denied('navigate', body, 'missing')

    def test_expired_pulse_after_4(self):
        self.before(4)
        self.denied('navigate', {'route_id': 'R', 'guide_id': 'H', 'station': '东口', 'tick': 16}, 'expired_pulse')

    def test_not_confirmed_after_9(self):
        self.before(9)
        self.denied('navigate', {'route_id': 'N', 'guide_id': 'H', 'station': '东口', 'tick': 13}, 'not_confirmed')

    def test_already_started_after_5(self):
        self.before(5)
        self.denied('navigate', {'route_id': 'R', 'guide_id': 'H', 'station': '东口', 'tick': 12}, 'already_started')

    def test_refresh_guide_after_7(self):
        self.before(7)
        self.denied('navigate', {'route_id': 'S', 'guide_id': 'H', 'station': '东口', 'tick': 13}, 'refresh_guide')
