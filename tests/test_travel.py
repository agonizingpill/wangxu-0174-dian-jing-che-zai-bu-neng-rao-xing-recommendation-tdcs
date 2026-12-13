from tests import StoreCase
from runtime.commands import run, query


class BusinessCases(StoreCase):
    def test_travel_outcome(self):
        self.before(2)
        result = run(self.path, 'travel', {'journey': 'J', 'corridor': 'G2', 'km': 20, 'reachable': 43, 'plug': 'GB', 'kwh': 30, 'budget': 60})
        for column, expected in {'kwh': 30}.items():
            self.assertEqual(expected, result[column])
        self.assertEqual(result, query(self.path, 'journeys', 'J'))

    def test_journeys_filter(self):
        self.before(3)
        items = query(self.path, 'journeys', criteria={'journey': 'J'})
        self.assertEqual(1, items['total'])
        self.assertEqual('J', items['items'][0]['journey'])

    def test_travel_idempotent_retry(self):
        self.before(2)
        body = {'journey': 'J', 'corridor': 'G2', 'km': 20, 'reachable': 43, 'plug': 'GB', 'kwh': 30, 'budget': 60}
        result = run(self.path, 'travel', body, token='retry')
        snapshot = self.state()
        self.assertEqual(result, run(self.path, 'travel', body, token='retry'))
        self.assertEqual(snapshot, self.state())

    def test_travel_stale_write(self):
        self.before(3)
        self.denied('travel', {'journey': 'J', 'corridor': 'G2', 'km': 20, 'reachable': 43, 'plug': 'GB', 'kwh': 30, 'budget': 60}, 'outdated', expected=0)

    def test_journeys_history(self):
        self.before(len(self.flow))
        latest = query(self.path, 'journeys', 'J')
        versions = query(self.path, 'journeys', 'J', history=True)
        self.assertEqual(latest, versions[-1]['snapshot'])
        self.assertEqual(list(range(1, latest['rev']+1)), [v['rev'] for v in versions])

    def test_missing_journey(self):
        self.before(2)
        body = {'journey': 'J', 'corridor': 'G2', 'km': 20, 'reachable': 43, 'plug': 'GB', 'kwh': 30, 'budget': 60}
        del body['journey']
        self.denied('travel', body, 'missing')

    def test_route_reversed_after_3(self):
        self.before(3)
        self.denied('travel', {'journey': 'J', 'corridor': 'G2', 'km': 19, 'reachable': 43, 'plug': 'GB', 'kwh': 30, 'budget': 60}, 'route_reversed')
