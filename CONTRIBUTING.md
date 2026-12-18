# Contributing

## Development setup

```bash
git clone https://github.com/marykozi/DataDecoy.git
cd DataDecoy
conda env create -f environment.yml   # installs DataDecoy in editable mode
conda activate datadecoy
python -m pytest
```

Without conda: create a Python 3.11+ environment, then `pip install -e ".[dev]"`.

Before committing:

```bash
ruff check .          # lint
ruff format .         # format
mypy                  # type check (public functions are typed)
python -m pytest
```

Or run `pre-commit install` once and Ruff runs on every commit. GitHub Actions runs the tests on Linux, macOS and Windows with Python 3.11 to 3.13.

## Guidelines

- Tests use artificial data generated in `tests/`; never add real or confidential data.
- Keep the code small and plain. Split modules by responsibility; keep small helpers private (`_name`) next to their callers rather than in a `utils` module.
- Comments explain why, not what. One-line docstrings and type hints on public functions. Section headers only in longer modules, as a plain comment with `# ---` underneath.
- Statistical tests use criteria fixed before results are seen; a known shortfall is marked `xfail` with its reason, never hidden by a looser limit.
- Benchmarks behind some decisions are in `benchmarks/`.
- Design decisions and their reasons are in `docs/DECISIONS.md`; architecture in `docs/ARCHITECTURE.md`; plans in `docs/ROADMAP.md`; technical limitations in `docs/KNOWN_ISSUES.md`.
