"""Regenerate the example files in this folder. All data is fictitious.

python examples/make_examples.py
"""

from pathlib import Path

from shiftpulse.demo import write_examples

if __name__ == "__main__":
    here = Path(__file__).parent
    write_examples(here)
    print("Examples written to", here)
