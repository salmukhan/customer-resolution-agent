"""Print a saved trace: python -m scripts.show_trace runs/<run>/<task_id>.json"""
import json
import sys
from pathlib import Path

from evals.traces import print_transcript


def main() -> None:
    data = json.loads(Path(sys.argv[1]).read_text())
    print_transcript(data["messages"])
    print(
        f"\nTASK {data['task_id']} | SUCCESS {data['success']} | usage {data['usage']}")


if __name__ == "__main__":
    main()
