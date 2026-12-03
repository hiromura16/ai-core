"""An in-memory DuckDB warehouse for the synthetic equipment fixtures."""

from collections.abc import Mapping, Sequence
from contextlib import contextmanager
import re

import duckdb


FIXTURES = (
    ("east-pump", "east", "pump", 12, "East site pump inspection interval is 12 days."),
    ("east-tank", "east", "tank", 30, "East site tank inspection interval is 30 days."),
    ("west-pump", "west", "pump", 21, "West site pump inspection interval is 21 days."),
    ("west-valve", "west", "valve", 45, "West site valve inspection interval is 45 days."),
)


@contextmanager
def warehouse():
    with duckdb.connect(config={
        "enable_external_access": "false",
        "autoinstall_known_extensions": "false",
        "autoload_known_extensions": "false",
        "lock_configuration": "true",
        "threads": "1",
        "memory_limit": "128MB",
        "max_temp_directory_size": "0B",
    }) as connection:
        connection.execute("""
            CREATE TABLE inspection (
                source_id VARCHAR PRIMARY KEY, site VARCHAR, equipment VARCHAR,
                interval_days INTEGER, passage VARCHAR
            )
        """)
        connection.executemany("INSERT INTO inspection VALUES (?, ?, ?, ?, ?)", FIXTURES)
        yield connection


def inspection_summary(site: str) -> dict:
    with warehouse() as db:
        count, shortest, longest = db.execute("""
            SELECT count(*), min(interval_days), max(interval_days)
            FROM inspection WHERE site = ?
        """, [site]).fetchone()
    return {"site": site, "equipment_count": count, "shortest_days": shortest, "longest_days": longest}


def search_inspections(
    site: str,
    query: str,
    limit: int = 3,
    *,
    query_vector: Sequence[float] | None = None,
    vectors: Mapping[str, Sequence[float]] | None = None,
) -> list[dict]:
    if not 1 <= limit <= 10 or not 1 <= len(query) <= 256:
        raise ValueError("Supply a query of 1–256 characters and a limit of 1–10.")
    if (query_vector is None) != (vectors is None):
        raise ValueError("Provide both query and document vectors for hybrid search.")
    terms = sorted(set(re.findall(r"[a-z0-9]+", query.lower())))
    with warehouse() as db:
        lexical = db.execute("""
            SELECT source_id,
                   list_count(list_filter(?::VARCHAR[], lambda token: contains(lower(passage), token))) AS hits
            FROM inspection WHERE site = ? AND hits > 0
            ORDER BY hits DESC, source_id
        """, [terms, site]).fetchall()
        scores = {source: 1 / (60 + rank) for rank, (source, _) in enumerate(lexical, start=1)}
        if vectors is not None:
            db.execute("CREATE TABLE vectors (source_id VARCHAR PRIMARY KEY, embedding FLOAT[])")
            if vectors:
                db.executemany("INSERT INTO vectors VALUES (?, ?)", list(vectors.items()))
            semantic = db.execute("""
                SELECT source_id FROM inspection JOIN vectors USING (source_id)
                WHERE site = ?
                ORDER BY list_cosine_similarity(embedding, ?::FLOAT[]) DESC, source_id
            """, [site, query_vector]).fetchall()
            for rank, (source,) in enumerate(semantic, start=1):
                scores[source] = scores.get(source, 0) + 1 / (60 + rank)

        ranked_ids = sorted(scores, key=lambda source: (-scores[source], source))[:limit]
        cursor = db.execute("""
            SELECT source_id, equipment, interval_days, passage
            FROM inspection WHERE site = ? AND source_id IN (SELECT unnest(?::VARCHAR[]))
        """, [site, ranked_ids])
        columns = [column[0] for column in cursor.description]
        by_id = {row[0]: dict(zip(columns, row, strict=True)) for row in cursor.fetchall()}
    return [by_id[source] for source in ranked_ids]
