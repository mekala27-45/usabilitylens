"""Command line: demo, eval, analyze. Exit 0 ok, 1 eval failure, 2 refused."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .analyze import analyze
from .evaluate import run_eval
from .export import to_html, to_json, to_markdown, to_text
from .ingest import parse_study
from .models import Refusal
from .sample import sample_json

_FORMATS = {"text": to_text, "markdown": to_markdown, "html": to_html, "json": to_json}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="usabilitylens")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("demo", help="run the planted sample study")
    sub.add_parser("eval", help="run labeled evaluation gates")
    analyze_parser = sub.add_parser("analyze", help="analyze a study file")
    analyze_parser.add_argument("file")
    analyze_parser.add_argument("--format", choices=sorted(_FORMATS), default="text")
    analyze_parser.add_argument("--out", help="directory for report exports")
    args = parser.parse_args(argv)

    if args.command == "eval":
        gates = run_eval()
        for name, passed, detail in gates:
            print(f"{'PASS' if passed else 'FAIL'} {name} {detail}".rstrip())
        failed = sum(1 for _, passed, _ in gates if not passed)
        print(f"{len(gates) - failed} of {len(gates)} gates passed")
        return 1 if failed else 0

    try:
        if args.command == "demo":
            report = analyze(parse_study(sample_json(), "sample.json"))
            print(to_text(report), end="")
            return 0
        text = Path(args.file).read_text(encoding="utf-8")
        report = analyze(parse_study(text, args.file))
    except Refusal as refusal:
        print("Refused input:", file=sys.stderr)
        for problem in refusal.problems:
            print(f"- {problem}", file=sys.stderr)
        return 2
    except OSError as exc:
        print(f"Cannot read input: {exc}", file=sys.stderr)
        return 2

    if args.out:
        out_dir = Path(args.out)
        out_dir.mkdir(parents=True, exist_ok=True)
        (out_dir / "report.md").write_text(to_markdown(report), encoding="utf-8")
        (out_dir / "report.html").write_text(to_html(report), encoding="utf-8")
        (out_dir / "report.json").write_text(to_json(report), encoding="utf-8")
        print(f"Wrote report.md, report.html, report.json to {out_dir}")
    else:
        print(_FORMATS[args.format](report), end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
