# Test Case Generator

CrewAI multi-agent workflow that turns software requirements into test scenarios, functional/API test cases, and executable pytest code — optionally fetched from and published back to Jira.

## What it does

Given a Jira issue (or a local requirements file), the crew runs these steps in sequence:

1. **Analyze requirements** — structure user stories, acceptance criteria, and ambiguities
2. **Design test scenarios** — risk-based, E2E, security, and failure-path scenarios
3. **Write functional test cases** — detailed manual/UI cases with steps and expected results
4. **Write API test cases** — HTTP method, payload, status codes, and contract checks
5. **Review & finalize** — coverage matrix and polished combined suite
6. **Generate pytest** — runnable `httpx` + pytest module under `output/tests/`
7. **Publish to Jira** (optional) — create linked issues for each finalized test case

## Project structure

```
testcasegenerator/
├── main.py                 # CLI entry point
├── crew.py                 # CrewAI agents, tasks, and crew wiring
├── config/
│   ├── agents.yaml         # Agent roles and goals
│   └── tasks.yaml          # Task descriptions and output files
├── tools/
│   ├── jira_client.py      # Jira REST helpers
│   ├── jira_fetch_tool.py  # Fetch requirements from Jira
│   └── jira_tool.py        # Create test-case issues in Jira
├── templates/
│   └── conftest.py         # Pytest fixtures copied into output
├── sample_requirements/
│   └── login_feature.md    # Example local requirements
├── output/                 # Generated artifacts (gitignored)
└── .env.example            # Environment variable template
```

## Prerequisites

- Python 3.10+
- An OpenAI API key (default LLM for CrewAI)
- Optional: Jira Cloud URL, email, and API token for fetch/publish

## Setup

```bash
python -m venv .venv

# Windows
.venv\Scripts\activate

# macOS / Linux
source .venv/bin/activate

pip install -r requirements.txt
cp .env.example .env
```

Edit `.env` with at least:

| Variable | Purpose |
|----------|---------|
| `OPENAI_API_KEY` | LLM access for CrewAI |
| `JIRA_URL` | e.g. `https://your-domain.atlassian.net` |
| `JIRA_EMAIL` | Atlassian account email |
| `JIRA_API_TOKEN` | [API token](https://id.atlassian.com/manage-profile/security/api-tokens) |
| `JIRA_PROJECT_KEY` | Project key used when publishing test cases |
| `JIRA_REQUIREMENT_KEY` | Default issue to pull requirements from |
| `API_BASE_URL` | Base URL for generated API tests (default `http://localhost:8000`) |

## Usage

### From Jira (default)

```bash
# Uses JIRA_REQUIREMENT_KEY from .env
python main.py

# Or pass an issue key explicitly
python main.py --jira-issue PROJ-123
```

### From a local file

```bash
python main.py --requirements sample_requirements/login_feature.md
```

### Useful flags

| Flag | Description |
|------|-------------|
| `-j` / `--jira-issue` | Jira issue key for requirements |
| `-r` / `--requirements` | Local markdown/text requirements file |
| `-f` / `--feature` | Override feature name used in outputs |
| `--api-base-url` | Override API base URL for generated tests |
| `--jira-parent` | Parent issue to link published test cases |
| `--skip-jira` | Generate artifacts only; do not publish to Jira |

### Run generated pytest

```bash
cd output
pytest tests/test_<feature_slug>.py -v
```

## Outputs

Artifacts land in `output/`:

| File | Contents |
|------|----------|
| `jira_requirements_raw.md` | Raw text pulled from Jira (when applicable) |
| `requirements_analyzed.md` | Structured requirements analysis |
| `test_scenarios.md` | Scenario catalog (SC-*) |
| `test_cases_draft.md` | Functional test cases (TC-*) |
| `api_test_cases_draft.md` | API test cases (API-*) |
| `test_cases_final.md` | Reviewed combined suite |
| `tests/test_<slug>.py` | Generated pytest module |
| `tests/conftest.py` | Shared fixtures (`api_client`, `auth_headers`, etc.) |
| `jira_publish_report.md` | Publish results (when Jira publish is enabled) |

## Agents

| Agent | Responsibility |
|-------|----------------|
| Requirements Analyst | Structure and validate requirements from Jira/file |
| Senior Scenario Architect | Risk-based scenario design |
| Test Case Writer | Functional/manual test cases |
| API Test Engineer | API cases and pytest generation |
| Test Case Reviewer | Review, coverage, optional Jira publish |

## Notes

- Publishing requires `JIRA_PROJECT_KEY` (and the usual Jira credentials). Without them, generation still runs; publish is skipped.
- Use `--skip-jira` when you only want local markdown and pytest output.
- Generated `output/` markdown and test files are gitignored by default.
