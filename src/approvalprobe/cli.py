import argparse
import sys
from pathlib import Path

from . import __version__
from .adapters.sqlite_mail import FAULTS
from .contracts import SetupError
from .report import render
from .runner import load_factory, run
from .scenarios import load


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Test what your approval gate actually protects.")
    parser.add_argument("--version", action="version", version=__version__)
    commands = parser.add_subparsers(dest="command", required=True)
    command = commands.add_parser("run", help="run a local approval lifecycle scenario suite")
    command.add_argument("suite", type=Path)
    command.add_argument("--adapter", default="sqlite", help="built-in name or module:factory")
    command.add_argument(
        "--fault",
        choices=("none", *FAULTS),
        default="none",
        help="plant a defect in the disposable SQLite example",
    )
    command.add_argument("--format", choices=("text", "json", "junit"), default="text")
    command.add_argument("--output", type=Path)
    args = parser.parse_args(argv)
    try:
        cases, digest = load(args.suite)
        report = run(cases, load_factory(args.adapter, args.fault), digest, args.adapter)
        output = render(report, args.format)
        if args.output:
            if args.output.resolve() == args.suite.resolve():
                raise SetupError("output cannot overwrite the scenario suite")
            args.output.parent.mkdir(parents=True, exist_ok=True)
            args.output.write_text(output, encoding="utf-8")
        else:
            sys.stdout.write(output)
        return report.exit_code
    except (SetupError, OSError) as exc:
        message = str(exc) if isinstance(exc, SetupError) else "cannot access input or output path"
        print(f"approvalprobe: {message}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
