from tests import StoreCase
from runtime.commands import run, query


class BusinessCases(StoreCase):
    def test_decode_outcome(self):
        self.before(1)
        result = run(self.path, 'decode', {'station': '东口', 'tick': 10, 'protocol': 'v2', 'payload': {'occupied': 6, 'watts': 60000, 'queue': 0}})
        for column, expected in {'power': 60, 'free': 2}.items():
            self.assertEqual(expected, result[column])
        self.assertEqual(result, query(self.path, 'pulses', '东口'))

    def test_pulses_filter(self):
        self.before(2)
        items = query(self.path, 'pulses', criteria={'station': '东口'})
        self.assertEqual(1, items['total'])
        self.assertEqual('东口', items['items'][0]['station'])

    def test_decode_idempotent_retry(self):
        self.before(1)
        body = {'station': '东口', 'tick': 10, 'protocol': 'v2', 'payload': {'occupied': 6, 'watts': 60000, 'queue': 0}}
        result = run(self.path, 'decode', body, token='retry')
        snapshot = self.state()
        self.assertEqual(result, run(self.path, 'decode', body, token='retry'))
        self.assertEqual(snapshot, self.state())

    def test_decode_stale_write(self):
        self.before(2)
        self.denied('decode', {'station': '东口', 'tick': 10, 'protocol': 'v2', 'payload': {'occupied': 6, 'watts': 60000, 'queue': 0}}, 'outdated', expected=0)

    def test_pulses_history(self):
        self.before(len(self.flow))
        latest = query(self.path, 'pulses', '东口')
        versions = query(self.path, 'pulses', '东口', history=True)
        self.assertEqual(latest, versions[-1]['snapshot'])
        self.assertEqual(list(range(1, latest['rev']+1)), [v['rev'] for v in versions])

    def test_missing_station(self):
        self.before(1)
        body = {'station': '东口', 'tick': 10, 'protocol': 'v2', 'payload': {'occupied': 6, 'watts': 60000, 'queue': 0}}
        del body['station']
        self.denied('decode', body, 'missing')

    def test_old_packet_after_2(self):
        self.before(2)
        self.denied('decode', {'station': '东口', 'tick': 10, 'protocol': 'v1', 'payload': {}}, 'old_packet')

    def test_old_packet_after_5(self):
        self.before(5)
        self.denied('decode', {'station': '东口', 'tick': 8, 'protocol': 'v1', 'payload': {}}, 'old_packet')
