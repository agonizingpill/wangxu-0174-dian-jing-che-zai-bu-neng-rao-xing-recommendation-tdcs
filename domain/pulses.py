"""厂商遥测解码的记录、数据约束与检索。"""
from dataclasses import dataclass, asdict, fields
from runtime.validation import check, require
from runtime.codec import decode, encode


@dataclass(slots=True)
class PulsesRecord:
    station: str
    tick: int
    protocol: str
    payload: dict
    free: int
    power: int
    queued: int
    station_rev: int
    usable: bool
    rev: int

    identity = 'station'
    schema = """
CREATE TABLE IF NOT EXISTS "pulses" (
    "station" TEXT NOT NULL PRIMARY KEY CHECK(length(trim("station")) > 0),
    "tick" INTEGER NOT NULL,
    "protocol" TEXT NOT NULL CHECK(length(trim("protocol")) > 0),
    "payload" TEXT NOT NULL CHECK(json_valid("payload") AND json_type("payload") = 'object'),
    "free" INTEGER NOT NULL,
    "power" INTEGER NOT NULL,
    "queued" INTEGER NOT NULL,
    "station_rev" INTEGER NOT NULL,
    "usable" INTEGER NOT NULL CHECK("usable" IN (0, 1)),
    "rev" INTEGER NOT NULL CHECK(rev > 0)
);
CREATE INDEX IF NOT EXISTS "pulses_protocol" ON "pulses"("protocol", "station");
"""

    def __post_init__(self):
        self.station = check('station', self.station, str)
        self.tick = check('tick', self.tick, int)
        self.protocol = check('protocol', self.protocol, str)
        self.payload = check('payload', self.payload, dict)
        self.free = check('free', self.free, int)
        self.power = check('power', self.power, int)
        self.queued = check('queued', self.queued, int)
        self.station_rev = check('station_rev', self.station_rev, int)
        self.usable = check('usable', self.usable, bool)
        self.rev = check('rev', self.rev, int)
        require(self.rev > 0, 'invalid_revision')

    def as_record(self):
        return asdict(self)

    def difference(self, previous):
        if previous is not None:
            require(previous[self.identity] == self.station, 'different_record')
            require(previous['rev'] + 1 == self.rev, 'revision_gap')
        else:
            require(self.rev == 1, 'no_predecessor')
        before = previous or {}
        changes = {}
        for field, value in self.as_record().items():
            if field in ('rev', self.identity):
                continue
            if field not in before or before[field] != value:
                changes[field] = {'from': before.get(field), 'to': value}
        return changes

    def write(self, db):
        parameters = (
            self.station,
            self.tick,
            self.protocol,
            encode(self.payload),
            self.free,
            self.power,
            self.queued,
            self.station_rev,
            self.usable,
            self.rev,
        )
        db.execute('''
            INSERT INTO "pulses" ("station", "tick", "protocol", "payload", "free", "power", "queued", "station_rev", "usable", "rev")
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT("station") DO UPDATE SET
                "tick" = excluded."tick",
                "protocol" = excluded."protocol",
                "payload" = excluded."payload",
                "free" = excluded."free",
                "power" = excluded."power",
                "queued" = excluded."queued",
                "station_rev" = excluded."station_rev",
                "usable" = excluded."usable",
                "rev" = excluded."rev"
        ''', parameters)

    @classmethod
    def unpack(cls, row):
        return cls(
            station=row['station'],
            tick=row['tick'],
            protocol=row['protocol'],
            payload=decode(row['payload']),
            free=row['free'],
            power=row['power'],
            queued=row['queued'],
            station_rev=row['station_rev'],
            usable=bool(row['usable']),
            rev=row['rev'],
        ).as_record()

    @classmethod
    def find(cls, db, ref):
        row = db.execute(
            'SELECT * FROM "pulses" WHERE "station" = ?', (ref,)
        ).fetchone()
        if row is None:
            return None
        return cls.unpack(row)

    @classmethod
    def scan(cls, db):
        cursor = db.execute('SELECT * FROM "pulses" ORDER BY "station"')
        return [cls.unpack(item) for item in cursor]

    @classmethod
    def select(cls, db, criteria, limit, offset):
        kinds = {column.name: column.type for column in fields(cls)}
        clauses = []
        parameters = []
        require(type(criteria) is dict, 'invalid_filter')
        for name, raw in criteria.items():
            require(name in kinds, 'unknown_filter', name)
            kind = kinds[name]
            value = check(name, raw, kind)
            if kind in (dict, list):
                value = encode(value)
            clauses.append(f'"{name}" = ?')
            parameters.append(value)
        condition = ' AND '.join(clauses) or '1'
        source = ' FROM "pulses" WHERE ' + condition
        count = db.execute('SELECT COUNT(*)' + source, parameters).fetchone()[0]
        cursor = db.execute(
            'SELECT *' + source + ' ORDER BY "station" LIMIT ? OFFSET ?',
            parameters + [limit, offset],
        )
        items = [cls.unpack(row) for row in cursor]
        end = offset + len(items)
        return {'total': count, 'items': items, 'next': end if end < count else None}
