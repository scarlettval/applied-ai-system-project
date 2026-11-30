"""PawPal+ CLI demo: build a household, print today's schedule, then the Care Guidelines Advisor review.

Usage:
    python main.py                           # original demo + advisor review
    python main.py --scenario busy_morning   # one of the scenarios in scenarios.py
    python main.py --all                     # advisor review for every scenario
    python main.py --no-gemini               # force the template explanation
"""

import argparse
import logging

from advisor import PlanAdvisor
from explain import explain
from pawpal_system import Scheduler, Task
from retriever import Retriever
from scenarios import SCENARIOS

LOG_FILE = "pawpal.log"


def setup_logging() -> None:
    """Everything (INFO and up) goes to pawpal.log; only warnings and errors are shown in the console."""
    file_handler = logging.FileHandler(LOG_FILE, encoding="utf8")
    file_handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s"))
    console = logging.StreamHandler()
    console.setLevel(logging.WARNING)
    console.setFormatter(logging.Formatter("  [log %(levelname)s] %(message)s"))
    logging.basicConfig(level=logging.INFO, handlers=[file_handler, console])


def print_header(title: str) -> None:
    """Print a section title with a rule under it."""
    print()
    print(title)
    print("-" * 60)


def print_tasks(tasks: list[Task]) -> None:
    """Print one line per task: time, title, pet, and status."""
    for task in tasks:
        time = task.start_time or task.preferred_time or "any time"
        status = "done" if task.completed else "to do"
        print(f"  {time:>8}  {task.title:<20} {task.pet_name:<6} [{status}]")


def print_schedule(scheduler: Scheduler) -> list[Task]:
    """Generate and print today's plan; return it."""
    print()
    print("=" * 60)
    print("Today's Schedule".center(60))
    print("=" * 60)
    plan = scheduler.generate_plan()
    print(scheduler.explain_plan(plan))
    print("=" * 60)
    return plan


def print_advisor_review(scheduler: Scheduler, plan: list[Task], advisor: PlanAdvisor, use_gemini: bool) -> None:
    """Retrieve guidelines, check the plan against them, and print findings plus the explanation."""
    print_header("Advisor review (care guidelines)")
    findings = advisor.review(scheduler, plan)
    if not findings:
        print("  No issues: the plan meets every guideline found for these pets.")
    for f in findings:
        if f.level == "info":
            print(f"  INFO     {f.message}")
        else:
            print(f"  WARNING  {f.message}")
            print(f"           confidence {f.confidence:.2f} ({f.confidence_label}) [source: {f.citation()}]")

    text, path = explain(findings, use_gemini=use_gemini)
    print_header(f"Advisor explanation ({path})")
    print(text)


def original_demo(advisor: PlanAdvisor, use_gemini: bool) -> None:
    """The Module 2 demo (sorting, filtering, conflicts, recurrence) with the advisor added after the schedule."""
    owner = SCENARIOS["jordan_demo"][0]()
    mochi = owner.get_pet("Mochi")
    scheduler = Scheduler(owner, day_start="08:00")

    print_header("All tasks, sorted by preferred time")
    print_tasks(scheduler.sort_by_time(owner.get_all_tasks()))

    print_header("Only Luna's tasks, sorted by time")
    print_tasks(scheduler.sort_by_time(scheduler.filter_tasks(pet_name="Luna")))

    print_header("Conflict check")
    warnings = scheduler.detect_conflicts()
    for warning in warnings:
        print(f"  WARNING: {warning}")
    if not warnings:
        print("  No conflicts.")

    plan = print_schedule(scheduler)
    print_advisor_review(scheduler, plan, advisor, use_gemini)

    print_header("Recurring tasks: marking Morning walk and Brush coat done")
    walk = next(t for t in mochi.tasks if t.title == "Morning walk")
    brush = next(t for t in mochi.tasks if t.title == "Brush coat")
    for task in (walk, brush):
        next_task = scheduler.mark_task_complete(task)
        print(f"  {task.title} ({task.frequency}) done -> next one due {next_task.due_date}")

    print_header("Mochi's unfinished tasks after that")
    for task in scheduler.filter_tasks(pet_name="Mochi", completed=False):
        print(f"  {task.title:<20} due {task.due_date}")


def run_scenario(name: str, advisor: PlanAdvisor, use_gemini: bool) -> None:
    """Print the schedule and advisor review for one scenario."""
    build, description, _ = SCENARIOS[name]
    print(f"\n### Scenario: {name} - {description}")
    scheduler = Scheduler(build(), day_start="08:00")
    plan = print_schedule(scheduler)
    print_advisor_review(scheduler, plan, advisor, use_gemini)


def main() -> None:
    parser = argparse.ArgumentParser(description="PawPal+ with the Care Guidelines Advisor")
    parser.add_argument("--scenario", choices=sorted(SCENARIOS), help="run one example household")
    parser.add_argument("--all", action="store_true", help="run every example household")
    parser.add_argument("--no-gemini", action="store_true", help="use the template explanation only")
    args = parser.parse_args()

    setup_logging()
    advisor = PlanAdvisor(Retriever("knowledge"))
    use_gemini = not args.no_gemini

    if args.all:
        for name in SCENARIOS:
            run_scenario(name, advisor, use_gemini)
    elif args.scenario:
        run_scenario(args.scenario, advisor, use_gemini)
    else:
        original_demo(advisor, use_gemini)


if __name__ == "__main__":
    main()
