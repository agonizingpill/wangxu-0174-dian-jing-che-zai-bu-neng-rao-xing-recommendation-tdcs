"""沿线站点的记录、数据约束与检索。"""
from dataclasses import dataclass, asdict, fields
from runtime.validation import check, require
from runtime.codec import decode, encode


@dataclass(slots=True)
class StationsRecord:
    station: str
    corridor: str
    km: int
    detour: int
    plugs: list
    sockets: int
    kw: int
    online: bool
    rev: int

    identity = 'station'
    schema = """
CREATE TABLE IF NOT EXISTS "stations" (
    "station" TEXT NOT NULL PRIMARY KEY CHECK(length(trim("station")) > 0),
    "corridor" TEXT NOT NULL CHECK(length(trim("corridor")) > 0),
    "km" INTEGER NOT NULL,
    "detour" INTEGER NOT NULL,
    "plugs" TEXT NOT NULL CHECK(json_valid("plugs") AND json_type("plugs") = 'array'),
    "sockets" INTEGER NOT NULL,
    "kw" INTEGER NOT NULL,
    "online" INTEGER NOT NULL CHECK("online" IN (0, 1)),
    "rev" INTEGER NOT NULL CHECK(rev > 0)
);
CREATE INDEX IF NOT EXISTS "stations_corridor" ON "stations"("corridor", "station");
"""

    def __post_init__(self):
        self.station = check('station', self.station, str)
        self.corridor = check('corridor', self.corridor, str)
        self.km = check('km', self.km, int)
        self.detour = check('detour', self.detour, int)
        self.plugs = check('plugs', self.plugs, list)
        self.sockets = check('sockets', self.sockets, int)
        self.kw = check('kw', self.kw, int)
        self.online = check('online', self.online, bool)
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
            self.corridor,
            self.km,
            self.detour,
            encode(self.plugs),
            self.sockets,
            self.kw,
            self.online,
            self.rev,
        )
        db.execute('''
            INSERT INTO "stations" ("station", "corridor", "km", "detour", "plugs", "sockets", "kw", "online", "rev")
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT("station") DO UPDATE SET
                "corridor" = excluded."corridor",
                "km" = excluded."km",
                "detour" = excluded."detour",
                "plugs" = excluded."plugs",
                "sockets" = excluded."sockets",
                "kw" = excluded."kw",
                "online" = excluded."online",
                "rev" = excluded."rev"
        ''', parameters)

    @classmethod
    def unpack(cls, row):
        return cls(
            station=row['station'],
            corridor=row['corridor'],
            km=row['km'],
            detour=row['detour'],
            plugs=decode(row['plugs']),
            sockets=row['sockets'],
            kw=row['kw'],
            online=bool(row['online']),
            rev=row['rev'],
        ).as_record()

    @classmethod
    def find(cls, db, ref):
        row = db.execute(
            'SELECT * FROM "stations" WHERE "station" = ?', (ref,)
        ).fetchone()
        if row is None:
            return None
        return cls.unpack(row)

    @classmethod
    def scan(cls, db):
        cursor = db.execute('SELECT * FROM "stations" ORDER BY "station"')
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
        source = ' FROM "stations" WHERE ' + condition
        count = db.execute('SELECT COUNT(*)' + source, parameters).fetchone()[0]
        cursor = db.execute(
            'SELECT *' + source + ' ORDER BY "station" LIMIT ? OFFSET ?',
            parameters + [limit, offset],
        )
        items = [cls.unpack(row) for row in cursor]
        end = offset + len(items)
        return {'total': count, 'items': items, 'next': end if end < count else None}
