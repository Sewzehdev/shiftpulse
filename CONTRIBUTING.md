# Contributing to ShiftPulse

Thanks for your interest! Contributions of any size are welcome: bug reports,
documentation, examples, translations and code. You can write issues and pull
requests in **English or Portuguese**.

## Where to start

- Issues labeled [`good first issue`](https://github.com/Sewzehdev/shiftpulse/labels/good%20first%20issue)
  are small and explain where to look in the code.
- Issues labeled [`help wanted`](https://github.com/Sewzehdev/shiftpulse/labels/help%20wanted)
  are bigger pieces of work.
- Before starting, leave a comment on the issue so nobody does the same work
  twice. For a new idea, open an issue first to talk about it.

## Set up your environment

You need Python 3.10 or newer and Git.

```bash
# 1. Fork the repository on GitHub, then clone your fork
git clone https://github.com/<your-user>/shiftpulse
cd shiftpulse

# 2. Create a virtual environment
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate

# 3. Install the project in editable mode with the dev tools
python -m pip install --upgrade pip   # old pip versions can't install it in editable mode
pip install -e ".[dev]"

# 4. Check that everything works
pytest
ruff check .
ruff format --check .
```

## Making a change

1. Create a branch: `git checkout -b fix/123-short-description`
   (or `feat/...`, `docs/...`).
2. Make the change and **add or update tests** in `tests/`. Examples in
   docstrings (`>>>`) run as tests too.
3. Run `pytest`, `ruff check .` and `ruff format .`.
4. Commit with a short message in the imperative: `Add Spanish messages`,
   `Fix projection when the shift has one hour`.
5. Push to your fork and open a pull request. Link the issue (`Fixes #123`)
   and describe how you tested.

The CI runs the tests on Linux and Windows with Python 3.10 to 3.13. A
maintainer will review your pull request; small follow-up changes are normal.

## Project layout

```
src/shiftpulse/
  tables.py     reading/writing CSV and Excel, column names, numbers
  scorecard.py  shifts, hourly scorecard, projection, alerts, chat message
  messages.py   every user-facing text, per language, and number formatting
  merge.py      merge repeated exports, newest row wins per key
  clean.py      text standardization and combining files
  demo.py       writes the fictitious example files
  cli.py        the `shiftpulse` command
tests/          pytest tests
examples/       fictitious sample files (regenerate with examples/make_examples.py)
```

## Common contributions

**A new column name.** Add it, normalized (lowercase, no accents, no spaces or
symbols), to `ALIASES` in `scorecard.py` or `KEY_ALIASES` in `merge.py`, and
add a test that loads a file with that header.

**A new language.** Copy the `"en"` block in `messages.py`, translate the values
(keep the `{placeholders}`), and add a test like `test_message_in_both_languages`.
The `--lang` option picks it up automatically.

**A bug.** Write a test that fails first, then fix it.

## Ground rules

- Never commit real company data, customer data or credentials. Sample files
  must be fictitious.
- Keep the core free of required dependencies; put optional ones in an extra
  (like `excel`).
- Be kind. This project follows the [Code of Conduct](CODE_OF_CONDUCT.md).
