#!/usr/bin/env python3
"""
batch_run.py — run plan mode over every PDF in a folder, one project per file.
Project names are derived from filenames: "ch01_the_beginning.pdf" -> project
"ch01_the_beginning".

Usage:
  python batch_run.py --input-dir ./chapters --mode plan
"""
import argparse
import glob
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from run_pipeline import run_pipeline


def main(input_dir, mode):
    pdfs = sorted(glob.glob(os.path.join(input_dir, "*.pdf")))
    if not pdfs:
        print(f"No PDFs found in {input_dir}")
        return
    for pdf_path in pdfs:
        project = os.path.splitext(os.path.basename(pdf_path))[0]
        print(f"\n########## {project} ##########")
        try:
            run_pipeline(project, source=pdf_path, mode=mode)
        except Exception as e:
            print(f"  FAILED: {project}: {e}")
            continue


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--input-dir", required=True)
    parser.add_argument("--mode", choices=["plan", "full"], default="plan")
    args = parser.parse_args()
    main(args.input_dir, args.mode)
