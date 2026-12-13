"""车辆补能需求的记录、数据约束与检索。"""
from dataclasses import dataclass, asdict, fields
from runtime.validation import check, require
from runtime.codec import decode, encode


@dataclass(slots=True)
class JourneysRecord:
    journey: str
    corridor: str
    km: int
    reachable: int
    plug: str
    kwh: int
    budget: int
    rev: int

    identity = 'journey'
    schema = """
CREATE TABLE IF NOT EXISTS "journeys" (
    "journey" TEXT NOT NULL PRIMARY KEY CHECK(length(trim("journey")) > 0),
    "corridor" TEXT NOT NULL CHECK(length(trim("corridor")) > 0),
    "km" INTEGER NOT NULL,
    "reachable" INTEGER NOT NULL,
    "plug" TEXT NOT NULL CHECK(length(trim("plug")) > 0),
    "kwh" INTEGER NOT NULL,
    "budget" INTEGER NOT NULL,
    "rev" INTEGER NOT NULL CHECK(rev > 0)
);
CREATE INDEX IF NOT EXISTS "journeys_corridor" ON "journeys"("corridor", "journey");
CREATE INDEX IF NOT EXISTS "journeys_plug" ON "journeys"("plug", "journey");
"""

    def __post_init__(self):
        self.journey = check('journey', self.journey, str)
        self.corridor = check('corridor', self.corridor, str)
        self.km = check('km', self.km, int)
        self.reachable = check('reachable', self.reachable, int)
        self.plug = check('plug', self.plug, str)
        self.kwh = check('kwh', self.kwh, int)
        self.budget = check('budget', self.budget, int)
        self.rev = check('rev', self.rev, int)
        require(self.rev > 0, 'invalid_revision')

    def as_record(self):
        return asdict(self)

    def difference(self, previous):
        if previous is not None:
            require(previous[self.identity] == self.journey, 'different_record')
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
            self.journey,
            self.corridor,
            self.km,
            self.reachable,
            self.plug,
            self.kwh,
            self.budget,
            self.rev,
        )
        db.execute('''
            INSERT INTO "journeys" ("journey", "corridor", "km", "reachable", "plug", "kwh", "budget", "rev")
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT("journey") DO UPDATE SET
                "corridor" = excluded."corridor",
                "km" = excluded."km",
                "reachable" = excluded."reachable",
                "plug" = excluded."plug",
                "kwh" = excluded."kwh",
                "budget" = excluded."budget",
                "rev" = excluded."rev"
        ''', parameters)

    @classmethod
    def unpack(cls, row):
        return cls(
            journey=row['journey'],
            corridor=row['corridor'],
            km=row['km'],
            reachable=row['reachable'],
            plug=row['plug'],
            kwh=row['kwh'],
            budget=row['budget'],
            rev=row['rev'],
        ).as_record()

    @classmethod
    def find(cls, db, ref):
        row = db.execute(
            'SELECT * FROM "journeys" WHERE "journey" = ?', (ref,)
        ).fetchone()
        if row is None:
            return None
        return cls.unpack(row)

    @classmethod
    def scan(cls, db):
        cursor = db.execute('SELECT * FROM "journeys" ORDER BY "journey"')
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
        source = ' FROM "journeys" WHERE ' + condition
        count = db.execute('SELECT COUNT(*)' + source, parameters).fetchone()[0]
        cursor = db.execute(
            'SELECT *' + source + ' ORDER BY "journey" LIMIT ? OFFSET ?',
            parameters + [limit, offset],
        )
        items = [cls.unpack(row) for row in cursor]
        end = offset + len(items)
        return {'total': count, 'items': items, 'next': end if end < count else None}
