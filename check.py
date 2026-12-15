import csv
from pathlib import Path

from bot import reply


def main():
    path = Path(__file__).with_name("questions.csv")
    with path.open(encoding="utf-8", newline="") as file:
        rows = list(csv.DictReader(file))

    correct = 0
    for number, row in enumerate(rows, start=1):
        result = reply(row["message"])
        good = result["type"] == row["type"]
        if good and row["type"] == "answer":
            expected = float(row["value"])
            value = result["value"]
            tolerance = 0.01 * abs(expected)
            good = type(value) in (int, float) and abs(value - expected) <= tolerance

        if good:
            correct += 1
        else:
            print(f"WRONG #{number}: {row['message']}")
            print(f"  Expected: {row['type']}, {row['value'] or 'None'}")
            print(f"  Got: {result}")

    print(f"{correct} of {len(rows)} correct")


if __name__ == "__main__":
    main()
