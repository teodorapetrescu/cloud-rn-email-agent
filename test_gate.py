"""Standalone test for the bi-weekly gate logic in main.py.

Run with:
    uv run python test_gate.py

No side effects — does not touch Confluence, Slack, Anthropic, or UiPath assets.
Only validates the date math.
"""

from datetime import datetime, timedelta

ANCHOR = datetime(2026, 5, 27)  # Must match the anchor in main.py


def should_run(date: datetime) -> bool:
    """Return True if the bi-weekly gate would allow a run on this date."""
    return (date - ANCHOR).days % 14 == 0


def main() -> None:
    today = datetime.today().replace(hour=0, minute=0, second=0, microsecond=0)

    print("=== Bi-weekly gate test ===\n")
    print(f"Anchor: {ANCHOR.strftime('%A, %Y-%m-%d')}\n")

    today_status = "RUN " if should_run(today) else "SKIP"
    print(f"Today: {today.strftime('%A, %Y-%m-%d')}  ->  {today_status}\n")

    print("Next 10 expected trigger Wednesdays (all should RUN):")
    for i in range(10):
        d = ANCHOR + timedelta(days=14 * i)
        status = "RUN " if should_run(d) else "SKIP"
        marker = "OK" if status == "RUN " else "FAIL"
        print(f"  {d.strftime('%a %Y-%m-%d')}  ->  {status}  [{marker}]")
    print()

    print("Off-week Wednesdays (all should SKIP):")
    for i in range(5):
        d = ANCHOR + timedelta(days=7 + 14 * i)
        status = "RUN " if should_run(d) else "SKIP"
        marker = "OK" if status == "SKIP" else "FAIL"
        print(f"  {d.strftime('%a %Y-%m-%d')}  ->  {status}  [{marker}]")
    print()

    print("Other days of week near anchor (all should SKIP):")
    for delta in [-2, -1, 1, 2, 6, 8]:
        d = ANCHOR + timedelta(days=delta)
        status = "RUN " if should_run(d) else "SKIP"
        marker = "OK" if status == "SKIP" else "FAIL"
        print(f"  {d.strftime('%a %Y-%m-%d')}  ->  {status}  [{marker}]")


if __name__ == "__main__":
    main()
