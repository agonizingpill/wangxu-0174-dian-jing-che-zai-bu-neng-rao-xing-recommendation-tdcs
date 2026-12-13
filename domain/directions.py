"""导航有效性核对的记录、数据约束与检索。"""
from dataclasses import dataclass, asdict, fields
from runtime.validation import check, require
from runtime.codec import decode, encode


@dataclass(slots=True)
class DirectionsRecord:
    route_id: str
    guide_id: str
    station: str
    tick: int
    minutes: int
    rev: int

    identity = 'route_id'
    schema = """
CREATE TABLE IF NOT EXISTS "directions" (
    "route_id" TEXT NOT NULL PRIMARY KEY CHECK(length(trim("route_id")) > 0),
    "guide_id" TEXT NOT NULL CHECK(length(trim("guide_id")) > 0),
    "station" TEXT NOT NULL CHECK(length(trim("station")) > 0),
    "tick" INTEGER NOT NULL,
    "minutes" INTEGER NOT NULL,
    "rev" INTEGER NOT NULL CHECK(rev > 0)
);
CREATE INDEX IF NOT EXISTS "directions_guide_id" ON "directions"("guide_id", "route_id");
CREATE INDEX IF NOT EXISTS "directions_station" ON "directions"("station", "route_id");
"""

    def __post_init__(self):
        self.route_id = check('route_id', self.route_id, str)
        self.guide_id = check('guide_id', self.guide_id, str)
        self.station = check('station', self.station, str)
        self.tick = check('tick', self.tick, int)
        self.minutes = check('minutes', self.minutes, int)
        self.rev = check('rev', self.rev, int)
        require(self.rev > 0, 'invalid_revision')

    def as_record(self):
        return asdict(self)

    def difference(self, previous):
        if previous is not None:
            require(previous[self.identity] == self.route_id, 'different_record')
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
            self.route_id,
            self.guide_id,
            self.station,
            self.tick,
            self.minutes,
            self.rev,
        )
        db.execute('''
            INSERT INTO "directions" ("route_id", "guide_id", "station", "tick", "minutes", "rev")
            VALUES (?, ?, ?, ?, ?, ?)
            ON CONFLICT("route_id") DO UPDATE SET
                "guide_id" = excluded."guide_id",
                "station" = excluded."station",
                "tick" = excluded."tick",
                "minutes" = excluded."minutes",
                "rev" = excluded."rev"
        ''', parameters)

    @classmethod
    def unpack(cls, row):
        return cls(
            route_id=row['route_id'],
            guide_id=row['guide_id'],
            station=row['station'],
            tick=row['tick'],
            minutes=row['minutes'],
            rev=row['rev'],
        ).as_record()

    @classmethod
    def find(cls, db, ref):
        row = db.execute(
            'SELECT * FROM "directions" WHERE "route_id" = ?', (ref,)
        ).fetchone()
        if row is None:
            return None
        return cls.unpack(row)

    @classmethod
    def scan(cls, db):
        cursor = db.execute('SELECT * FROM "directions" ORDER BY "route_id"')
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
        source = ' FROM "directions" WHERE ' + condition
        count = db.execute('SELECT COUNT(*)' + source, parameters).fetchone()[0]
        cursor = db.execute(
            'SELECT *' + source + ' ORDER BY "route_id" LIMIT ? OFFSET ?',
            parameters + [limit, offset],
        )
        items = [cls.unpack(row) for row in cursor]
        end = offset + len(items)
        return {'total': count, 'items': items, 'next': end if end < count else None}
