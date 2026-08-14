#!/usr/bin/env python3
"""Finalize E02c using the shared E02-family manifest implementation."""

import os

os.environ["EVALUATION_EXPERIMENT_ID"] = "E02c"
os.environ["EVALUATION_OUTPUT_NAME"] = "E02c_20260812"

from experiments.adaptive_20.finalize_e02 import main


if __name__ == "__main__":
    main()
