#!/usr/bin/env python
"""Run metadata extraction tests."""

import subprocess
import sys

def run_tests():
    """Run pytest on test_chunking_metadata.py."""
    result = subprocess.run(
        [sys.executable, "-m", "pytest", 
         "tests/test_chunking_metadata.py", 
         "-v"],
        cwd="/media/data/workspace/ai/ragdbman"
    )
    return result.returncode

if __name__ == "__main__":
    exit_code = run_tests()
    sys.exit(exit_code)
