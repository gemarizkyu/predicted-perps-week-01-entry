#!/usr/bin/env python3
"""Sandbox entrypoint: hand the bind receipt to the grader.

Runs offline with no secrets; the live bot is bot.py, run by the
entrant against predicted.gg's paper markets during the race week.
"""
import os
import shutil


def main():
    here = os.path.dirname(os.path.abspath(__file__))
    source = os.path.join(here, "PREDICTED.json")
    os.makedirs("/output", exist_ok=True)
    shutil.copyfile(source, "/output/PREDICTED.json")
    print("PREDICTED.json copied to /output/PREDICTED.json")


if __name__ == "__main__":
    main()
