#!/usr/bin/env python3
"""Generate test cases from Jira requirements using a CrewAI multi-agent workflow."""

import argparse
import os
import sys
from pathlib import Path

from dotenv import load_dotenv

from crew import TestCaseGeneratorCrew, jira_is_configured, prepare_output_dirs, slugify
from tools.jira_client import fetch_issue_requirements, jira_is_configured as jira_fetch_configured

PROJECT_ROOT = Path(__file__).parent
DEFAULT_API_BASE_URL = "http://localhost:8000"


def load_requirements_from_file(path: Path) -> tuple[str, str, str]:
    """Return (feature_name, requirements, jira_issue_key)."""
    if not path.exists():
        raise FileNotFoundError(f"Requirements file not found: {path}")
    content = path.read_text(encoding="utf-8")
    feature_name = path.stem.replace("_", " ").title()
    return feature_name, content, ""


def load_requirements_from_jira(issue_key: str) -> tuple[str, str, str]:
    """Return (feature_name, requirements, jira_issue_key)."""
    data = fetch_issue_requirements(issue_key)
    return data["feature_name"], data["requirements"], data["issue_key"]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Generate test scenarios, test cases, and pytest from Jira requirements."
    )
    source = parser.add_mutually_exclusive_group()
    source.add_argument(
        "--jira-issue",
        "-j",
        type=str,
        default=os.getenv("JIRA_REQUIREMENT_KEY", ""),
        help="Jira issue key to fetch requirements from (default source).",
    )
    source.add_argument(
        "--requirements",
        "-r",
        type=Path,
        default=None,
        help="Optional fallback: load requirements from a local file instead of Jira.",
    )
    parser.add_argument(
        "--feature",
        "-f",
        type=str,
        default=None,
        help="Override feature name (defaults to Jira summary or file stem).",
    )
    parser.add_argument(
        "--api-base-url",
        type=str,
        default=os.getenv("API_BASE_URL", DEFAULT_API_BASE_URL),
        help="Base URL for API tests (default: http://localhost:8000).",
    )
    parser.add_argument(
        "--jira-parent",
        type=str,
        default=os.getenv("JIRA_PARENT_KEY", ""),
        help="Jira issue key to link generated test cases to (defaults to --jira-issue).",
    )
    parser.add_argument(
        "--skip-jira",
        action="store_true",
        help="Skip publishing test cases to Jira even if credentials are configured.",
    )
    return parser.parse_args()


def resolve_requirements(args: argparse.Namespace) -> tuple[str, str, str]:
    """Return (feature_name, requirements, jira_issue_key)."""
    if args.requirements:
        feature_name, requirements, jira_key = load_requirements_from_file(args.requirements)
    elif args.jira_issue:
        if not jira_fetch_configured():
            raise RuntimeError(
                "Jira credentials required. Set JIRA_URL, JIRA_EMAIL, JIRA_API_TOKEN in .env"
            )
        feature_name, requirements, jira_key = load_requirements_from_jira(args.jira_issue)
    else:
        raise RuntimeError(
            "No requirements source specified.\n"
            "  Set JIRA_REQUIREMENT_KEY in .env, or pass --jira-issue PROJ-123\n"
            "  Or use --requirements path/to/file.md for local fallback"
        )

    if args.feature:
        feature_name = args.feature

    return feature_name, requirements, jira_key


def run() -> None:
    load_dotenv(PROJECT_ROOT / ".env")

    args = parse_args()
    feature_name, requirements, jira_issue_key = resolve_requirements(args)
    feature_slug = slugify(feature_name)

    jira_parent = args.jira_parent or jira_issue_key
    include_jira = not args.skip_jira and jira_is_configured()
    if not args.skip_jira and not jira_is_configured():
        print("Note: Jira publish credentials not set — publishing step will be skipped.\n")

    prepare_output_dirs(PROJECT_ROOT)

    # Save raw Jira requirements for traceability
    output_dir = PROJECT_ROOT / "output"
    if jira_issue_key:
        (output_dir / "jira_requirements_raw.md").write_text(requirements, encoding="utf-8")

    inputs = {
        "feature_name": feature_name,
        "feature_slug": feature_slug,
        "requirements": requirements,
        "jira_issue_key": jira_issue_key or "N/A",
        "api_base_url": args.api_base_url.rstrip("/"),
        "jira_enabled": str(include_jira).lower(),
        "jira_parent_key": jira_parent,
    }

    print(f"\nFeature:      {feature_name}")
    if jira_issue_key:
        print(f"Jira source:  {jira_issue_key}")
    else:
        print(f"Source file:  {args.requirements}")
    print(f"API base URL: {args.api_base_url}")
    print(f"Jira publish: {'enabled' if include_jira else 'disabled'}")
    if jira_parent:
        print(f"Jira parent:  {jira_parent}")
    print("\nStarting test case generation crew...\n")

    os.environ["CREW_INCLUDE_JIRA"] = str(include_jira).lower()
    result = TestCaseGeneratorCrew().crew().kickoff(inputs=inputs)

    tests_dir = output_dir / "tests"

    print("\n" + "=" * 60)
    print("Generation complete!")
    if jira_issue_key:
        print(f"  Jira raw req:      {output_dir / 'jira_requirements_raw.md'}")
    print(f"  Analyzed req:      {output_dir / 'requirements_analyzed.md'}")
    print(f"  Test scenarios:    {output_dir / 'test_scenarios.md'}")
    print(f"  Functional draft:  {output_dir / 'test_cases_draft.md'}")
    print(f"  API draft:         {output_dir / 'api_test_cases_draft.md'}")
    print(f"  Final suite:       {output_dir / 'test_cases_final.md'}")
    print(f"  Pytest module:     {tests_dir / f'test_{feature_slug}.py'}")
    print(f"  Pytest conftest:   {tests_dir / 'conftest.py'}")
    if include_jira:
        print(f"  Jira report:       {output_dir / 'jira_publish_report.md'}")
    print("=" * 60)
    print("\nRun generated API tests:")
    print(f"  cd {tests_dir.parent}")
    print(f"  pytest tests/test_{feature_slug}.py -v")
    print(f"\nPreview (last 400 chars):\n{result.raw[-400:]}")


if __name__ == "__main__":
    try:
        run()
    except (FileNotFoundError, RuntimeError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        sys.exit(1)
    except KeyboardInterrupt:
        print("\nAborted.", file=sys.stderr)
        sys.exit(130)
