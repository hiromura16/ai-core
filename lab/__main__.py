"""Run the synthetic SQL, retrieval, model evaluation and monitoring lab."""

import argparse
import json
import os
from pathlib import Path
import re

from lab.audit import audit, performance, recent_events
from lab.local_model import LocalModel
from lab.metrics import serve
from lab.warehouse import FIXTURES, inspection_summary, search_inspections


CASES = (
    ("east", "What is the pump inspection interval?", "east-pump", 12),
    ("west", "What is the pump inspection interval?", "west-pump", 21),
    ("unknown", "What is the pump inspection interval?", None, None),
)


def lookup(args) -> list[dict]:
    with audit("duckdb.search") as event:
        rows = search_inspections(args.site, args.query, args.limit)
        event["rows_returned"] = len(rows)
        return rows


def summarize(site: str) -> dict:
    with audit("duckdb.summary") as event:
        result = inspection_summary(site)
        event["rows_returned"] = result["equipment_count"]
        return result


def evaluate(model: LocalModel | None) -> list[dict]:
    if model:
        questions = list(dict.fromkeys(question for _, question, _, _ in CASES))
        inputs = [f"search_document: {row[4]}" for row in FIXTURES]
        inputs.extend(f"search_query: {question}" for question in questions)
        with audit("llm.embed", model="foundation-embeddings") as event:
            embeddings = model.embed(inputs)
            event["rows_returned"] = len(embeddings)
        vectors = dict(zip((row[0] for row in FIXTURES), embeddings[:len(FIXTURES)], strict=True))
        queries = dict(zip(questions, embeddings[len(FIXTURES):], strict=True))
    report = []
    for site, question, expected_source, expected_days in CASES:
        with audit("duckdb.search") as event:
            lexical = search_inspections(site, question, 1)
            event["rows_returned"] = len(lexical)
        observed = lexical[0] if lexical else {}
        item = {
            "site": site,
            "expected_source": expected_source,
            "expected_days": expected_days,
            "lexical_match": observed.get("source_id") == expected_source
            and observed.get("interval_days") == expected_days,
        }
        if model:
            with audit("duckdb.search") as event:
                hits = search_inspections(site, question, 1, query_vector=queries[question], vectors=vectors)
                event["rows_returned"] = len(hits)
            item["hybrid_match"] = (hits[0]["source_id"] if hits else None) == expected_source
            if hits:
                with audit("llm.answer", model="foundation-chat") as event:
                    answer, total_tokens = model.answer(question, hits)
                    event["total_tokens"] = total_tokens
                numbers = re.findall(r"\d+", answer)
                item["answer_match"] = numbers == [str(expected_days)]
            else:
                item["answer_match"] = expected_days is None
        report.append(item)
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    summary = commands.add_parser("summary")
    summary.add_argument("site")
    search = commands.add_parser("search")
    search.add_argument("site")
    search.add_argument("query")
    search.add_argument("--limit", type=int, default=3)
    evaluate_command = commands.add_parser("evaluate")
    evaluate_command.add_argument("--with-model", action="store_true")
    evaluate_command.add_argument("--port", type=int, default=18882)
    evaluate_command.add_argument("--models-env", type=Path)
    commands.add_parser("audit").add_argument("--limit", type=int, default=20)
    commands.add_parser("performance")
    commands.add_parser("metrics").add_argument("--port", type=int, default=18885, choices=range(1, 65536), metavar="PORT")
    args = parser.parse_args()
    report = None
    try:
        if args.command == "summary":
            result = summarize(args.site)
        elif args.command == "search":
            result = lookup(args)
        elif args.command == "evaluate":
            model = None
            if args.with_model:
                key = os.environ.get("LITELLM_API_KEY", "")
                if args.models_env:
                    key = next((
                        line.partition("=")[2] for line in args.models_env.read_text().splitlines()
                        if line.startswith("LITELLM_MASTER_KEY=")
                    ), "")
                model = LocalModel(key, args.port)
            report = evaluate(model)
            result = report
        elif args.command == "audit":
            result = recent_events(args.limit)
        elif args.command == "performance":
            result = performance()
        else:
            serve(args.port)
            return
    except (ValueError, RuntimeError) as error:
        parser.exit(1, f"{error}\n")
    print(json.dumps(result, indent=2))
    if report and any(not value for row in report for key, value in row.items() if key.endswith("_match")):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
