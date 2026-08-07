"""CrewAI tool for fetching requirements from Jira issues."""

from typing import Type

from crewai.tools import BaseTool
from pydantic import BaseModel, Field

from tools.jira_client import fetch_issue_requirements


class JiraFetchRequirementsInput(BaseModel):
    issue_key: str = Field(
        ...,
        description="Jira issue key to fetch requirements from, e.g. PROJ-123",
    )


class JiraFetchRequirementsTool(BaseTool):
    name: str = "jira_fetch_requirements"
    description: str = (
        "Fetch requirements, description, acceptance criteria, sub-tasks, and linked "
        "issues from a Jira issue key. Returns formatted Markdown requirements."
    )
    args_schema: Type[BaseModel] = JiraFetchRequirementsInput

    def _run(self, issue_key: str) -> str:
        try:
            data = fetch_issue_requirements(issue_key)
            return data["requirements"]
        except Exception as exc:
            return f"Failed to fetch Jira issue {issue_key}: {exc}"
