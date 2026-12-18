import argparse
import sys

from . import __version__
from .core import ENGINES, ROUGHNESS, load_config, synthesize_file
from .io import DataDecoyError


def _print_table(s, label, indent="  "):
    kinds = ", ".join(f"{v} {k}" for k, v in s.get("kinds", {}).items())
    print(f"{indent}{label}{s['rows']} rows x {s['columns']} columns" + (f" ({kinds})" if kinds else ""))
    sim = s.get("similarity")
    if sim:
        print(
            f"{indent}  worst-case distance to source: " + ", ".join(f"{k} {v:.3f}" for k, v in sim.items() if v == v)
        )
    for w in s.get("warnings", []):
        print(f"{indent}  WARNING: {w}")
    if s.get("kept_verbatim"):
        print(f"{indent}  WARNING: copied unchanged (identifier-like): {', '.join(map(str, s['kept_verbatim']))}")


def _print_summary(result):
    print(f"{result['source']} -> {result['output']}")
    print(f"seed {result['seed']}, engine {result['engine']}, roughness {result['roughness']}")
    for name, s in result["sheets"].items():
        if "tables" in s:
            print(f"  sheet '{name}': {len(s['tables'])} table(s) synthesised, {s['kept']} text block(s) kept")
            for t in s["tables"]:
                _print_table(t, f"{t['range']}: ", indent="    ")
        else:
            _print_table(s, f"sheet '{name}': " if name else "")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="datadecoy", description="Make synthetic replicas of data files.")
    parser.add_argument("--version", action="version", version=__version__)
    sub = parser.add_subparsers(dest="command", required=True)
    synth = sub.add_parser("synth", help="synthesise one CSV, TSV or XLSX file")
    synth.add_argument("source")
    synth.add_argument("-o", "--output", required=True)
    synth.add_argument("--seed", type=int, help="same seed repeats the output; omit for a new random seed")
    synth.add_argument("--engine", choices=list(ENGINES))
    synth.add_argument("--roughness", choices=list(ROUGHNESS))
    synth.add_argument("--config", help="TOML file with seed, engine, roughness, overwrite")
    synth.add_argument("--overwrite", action="store_true", default=None, help="replace an existing output file")
    args = parser.parse_args(argv)

    try:
        settings = load_config(args.config) if args.config else {}
        for key in ("seed", "engine", "roughness", "overwrite"):
            if getattr(args, key) is not None:
                settings[key] = getattr(args, key)
        result = synthesize_file(args.source, args.output, **settings)
    except (DataDecoyError, OSError) as e:
        print(f"datadecoy: error: {e}", file=sys.stderr)
        return 1
    _print_summary(result)
    return 0


if __name__ == "__main__":
    sys.exit(main())
