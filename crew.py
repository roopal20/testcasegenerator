import os
import re
import shutil
from pathlib import Path

from crewai import Agent, Crew, Process, Task
from crewai.project import CrewBase, agent, crew, task
from crewai_tools import FileReadTool

from tools.jira_fetch_tool import JiraFetchRequirementsTool
from tools.jira_tool import JiraCreateTestCaseTool

CONFIG_DIR = Path(__file__).parent / "config"
TEMPLATES_DIR = Path(__file__).parent / "templates"


@CrewBase
class TestCaseGeneratorCrew:
    """Crew that analyzes Jira requirements, designs scenarios, and generates tests."""

    agents_config = str(CONFIG_DIR / "agents.yaml")
    tasks_config = str(CONFIG_DIR / "tasks.yaml")

    @agent
    def requirements_analyst(self) -> Agent:
        return Agent(
            config=self.agents_config["requirements_analyst"],
            verbose=True,
            tools=[JiraFetchRequirementsTool(), FileReadTool()],
        )

    @agent
    def senior_scenario_architect(self) -> Agent:
        return Agent(
            config=self.agents_config["senior_scenario_architect"],
            verbose=True,
            tools=[FileReadTool()],
        )

    @agent
    def test_case_writer(self) -> Agent:
        return Agent(
            config=self.agents_config["test_case_writer"],
            verbose=True,
            tools=[FileReadTool()],
        )

    @agent
    def api_test_engineer(self) -> Agent:
        return Agent(
            config=self.agents_config["api_test_engineer"],
            verbose=True,
            tools=[FileReadTool()],
        )

    @agent
    def test_case_reviewer(self) -> Agent:
        include_jira = os.getenv("CREW_INCLUDE_JIRA", "true").lower() == "true"
        tools = [JiraCreateTestCaseTool()] if include_jira else []
        return Agent(
            config=self.agents_config["test_case_reviewer"],
            verbose=True,
            tools=tools,
        )

    @task
    def analyze_requirements(self) -> Task:
        return Task(
            config=self.tasks_config["analyze_requirements"],
            markdown=True,
        )

    @task
    def generate_test_scenarios(self) -> Task:
        return Task(
            config=self.tasks_config["generate_test_scenarios"],
            markdown=True,
        )

    @task
    def write_test_cases(self) -> Task:
        return Task(
            config=self.tasks_config["write_test_cases"],
            markdown=True,
        )

    @task
    def write_api_test_cases(self) -> Task:
        return Task(
            config=self.tasks_config["write_api_test_cases"],
            markdown=True,
        )

    @task
    def review_test_cases(self) -> Task:
        return Task(
            config=self.tasks_config["review_test_cases"],
            markdown=True,
        )

    @task
    def generate_pytest_code(self) -> Task:
        return Task(
            config=self.tasks_config["generate_pytest_code"],
        )

    @task
    def publish_to_jira(self) -> Task:
        return Task(
            config=self.tasks_config["publish_to_jira"],
            markdown=True,
        )

    @crew
    def crew(self) -> Crew:
        include_jira = os.getenv("CREW_INCLUDE_JIRA", "true").lower() == "true"
        tasks = [
            self.analyze_requirements(),
            self.generate_test_scenarios(),
            self.write_test_cases(),
            self.write_api_test_cases(),
            self.review_test_cases(),
            self.generate_pytest_code(),
        ]
        if include_jira:
            tasks.append(self.publish_to_jira())

        return Crew(
            agents=self.agents,
            tasks=tasks,
            process=Process.sequential,
            verbose=True,
        )


def slugify(name: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "_", name.lower()).strip("_")
    return slug or "feature"


def prepare_output_dirs(project_root: Path) -> None:
    tests_dir = project_root / "output" / "tests"
    tests_dir.mkdir(parents=True, exist_ok=True)

    conftest_src = TEMPLATES_DIR / "conftest.py"
    conftest_dst = tests_dir / "conftest.py"
    if conftest_src.exists():
        shutil.copy2(conftest_src, conftest_dst)


def jira_is_configured() -> bool:
    from tools.jira_client import jira_is_configured as _configured

    return _configured() and bool(os.getenv("JIRA_PROJECT_KEY"))
