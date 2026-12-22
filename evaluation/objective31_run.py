"""Synthetic-only comparison; original benchmark and runtime remain frozen."""
from unittest.mock import patch
from evaluation.objective29.run import main
from evaluation.objective31 import IsolatedInterpreter

if __name__ == "__main__":
    with patch("evaluation.objective28.run.FixtureInterpreter", IsolatedInterpreter):
        main()
