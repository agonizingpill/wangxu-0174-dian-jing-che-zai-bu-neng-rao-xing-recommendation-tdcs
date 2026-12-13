"""充电时延排序的记录、数据约束与检索。"""
from dataclasses import dataclass, asdict, fields
from runtime.validation import check, require
from runtime.codec import decode, encode


@dataclass(slots=True)
class GuidesRecord:
    guide_id: str
    journey: str
    tick: int
    choices: list
    reserves: list
    eta: dict
    snapshots: dict
    travel_rev: int
    rev: int

    identity = 'guide_id'
    schema = """
CREATE TABLE IF NOT EXISTS "guides" (
    "guide_id" TEXT NOT NULL PRIMARY KEY CHECK(length(trim("guide_id")) > 0),
    "journey" TEXT NOT NULL CHECK(length(trim("journey")) > 0),
    "tick" INTEGER NOT NULL,
    "choices" TEXT NOT NULL CHECK(json_valid("choices") AND json_type("choices") = 'array'),
    "reserves" TEXT NOT NULL CHECK(json_valid("reserves") AND json_type("reserves") = 'array'),
    "eta" TEXT NOT NULL CHECK(json_valid("eta") AND json_type("eta") = 'object'),
    "snapshots" TEXT NOT NULL CHECK(json_valid("snapshots") AND json_type("snapshots") = 'object'),
    "travel_rev" INTEGER NOT NULL,
    "rev" INTEGER NOT NULL CHECK(rev > 0)
);
CREATE INDEX IF NOT EXISTS "guides_journey" ON "guides"("journey", "guide_id");
"""

    def __post_init__(self):
        self.guide_id = check('guide_id', self.guide_id, str)
        self.journey = check('journey', self.journey, str)
        self.tick = check('tick', self.tick, int)
        self.choices = check('choices', self.choices, list)
        self.reserves = check('reserves', self.reserves, list)
        self.eta = check('eta', self.eta, dict)
        self.snapshots = check('snapshots', self.snapshots, dict)
        self.travel_rev = check('travel_rev', self.travel_rev, int)
        self.rev = check('rev', self.rev, int)
        require(self.rev > 0, 'invalid_revision')

    def as_record(self):
        return asdict(self)

    def difference(self, previous):
        if previous is not None:
            require(previous[self.identity] == self.guide_id, 'different_record')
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
            self.guide_id,
            self.journey,
            self.tick,
            encode(self.choices),
            encode(self.reserves),
            encode(self.eta),
            encode(self.snapshots),
            self.travel_rev,
            self.rev,
        )
        db.execute('''
            INSERT INTO "guides" ("guide_id", "journey", "tick", "choices", "reserves", "eta", "snapshots", "travel_rev", "rev")
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT("guide_id") DO UPDATE SET
                "journey" = excluded."journey",
                "tick" = excluded."tick",
                "choices" = excluded."choices",
                "reserves" = excluded."reserves",
                "eta" = excluded."eta",
                "snapshots" = excluded."snapshots",
                "travel_rev" = excluded."travel_rev",
                "rev" = excluded."rev"
        ''', parameters)

    @classmethod
    def unpack(cls, row):
        return cls(
            guide_id=row['guide_id'],
            journey=row['journey'],
            tick=row['tick'],
            choices=decode(row['choices']),
            reserves=decode(row['reserves']),
            eta=decode(row['eta']),
            snapshots=decode(row['snapshots']),
            travel_rev=row['travel_rev'],
            rev=row['rev'],
        ).as_record()

    @classmethod
    def find(cls, db, ref):
        row = db.execute(
            'SELECT * FROM "guides" WHERE "guide_id" = ?', (ref,)
        ).fetchone()
        if row is None:
            return None
        return cls.unpack(row)

    @classmethod
    def scan(cls, db):
        cursor = db.execute('SELECT * FROM "guides" ORDER BY "guide_id"')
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
        source = ' FROM "guides" WHERE ' + condition
        count = db.execute('SELECT COUNT(*)' + source, parameters).fetchone()[0]
        cursor = db.execute(
            'SELECT *' + source + ' ORDER BY "guide_id" LIMIT ? OFFSET ?',
            parameters + [limit, offset],
        )
        items = [cls.unpack(row) for row in cursor]
        end = offset + len(items)
        return {'total': count, 'items': items, 'next': end if end < count else None}
