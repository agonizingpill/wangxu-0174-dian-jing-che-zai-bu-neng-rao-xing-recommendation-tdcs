from tests import StoreCase
from runtime.commands import run, query


class BusinessCases(StoreCase):
    def test_guide_outcome(self):
        self.before(3)
        result = run(self.path, 'guide', {'guide_id': 'H', 'journey': 'J', 'tick': 11})
        for column, expected in {'choices': ['东口']}.items():
            self.assertEqual(expected, result[column])
        self.assertEqual(result, query(self.path, 'guides', 'H'))

    def test_guides_filter(self):
        self.before(4)
        items = query(self.path, 'guides', criteria={'guide_id': 'H'})
        self.assertEqual(1, items['total'])
        self.assertEqual('H', items['items'][0]['guide_id'])

    def test_guide_idempotent_retry(self):
        self.before(3)
        body = {'guide_id': 'H', 'journey': 'J', 'tick': 11}
        result = run(self.path, 'guide', body, token='retry')
        snapshot = self.state()
        self.assertEqual(result, run(self.path, 'guide', body, token='retry'))
        self.assertEqual(snapshot, self.state())

    def test_guide_stale_write(self):
        self.before(4)
        self.denied('guide', {'guide_id': 'H', 'journey': 'J', 'tick': 11}, 'outdated', expected=0)

    def test_guides_history(self):
        self.before(len(self.flow))
        latest = query(self.path, 'guides', 'H')
        versions = query(self.path, 'guides', 'H', history=True)
        self.assertEqual(latest, versions[-1]['snapshot'])
        self.assertEqual(list(range(1, latest['rev']+1)), [v['rev'] for v in versions])

    def test_missing_guide_id(self):
        self.before(3)
        body = {'guide_id': 'H', 'journey': 'J', 'tick': 11}
        del body['guide_id']
        self.denied('guide', body, 'missing')

    def test_unknown_journey_after_3(self):
        self.before(3)
        self.denied('guide', {'guide_id': 'Q', 'journey': 'K', 'tick': 11}, 'unknown_journey')

    def test_stale_guidance_after_5(self):
        self.before(5)
        self.denied('guide', {'guide_id': 'H', 'journey': 'J', 'tick': 10}, 'stale_guidance')
