"""Shared Jira Cloud client utilities."""

from __future__ import annotations

import os
from typing import Any

import requests


def jira_is_configured() -> bool:
    required = ("JIRA_URL", "JIRA_EMAIL", "JIRA_API_TOKEN")
    return all(os.getenv(key) for key in required)


def _auth() -> tuple[str, str]:
    return os.environ["JIRA_EMAIL"], os.environ["JIRA_API_TOKEN"]


def _base_url() -> str:
    return os.environ["JIRA_URL"].rstrip("/")


def _headers() -> dict[str, str]:
    return {"Accept": "application/json", "Content-Type": "application/json"}


def adf_to_text(node: Any) -> str:
    """Convert Atlassian Document Format to plain text."""
    if node is None:
        return ""
    if isinstance(node, str):
        return node
    if isinstance(node, list):
        return "".join(adf_to_text(item) for item in node)

    node_type = node.get("type", "")
    content = node.get("content", [])

    if node_type == "text":
        return node.get("text", "")
    if node_type == "hardBreak":
        return "\n"
    if node_type == "paragraph":
        return adf_to_text(content) + "\n"
    if node_type in ("heading", "blockquote"):
        return adf_to_text(content) + "\n"
    if node_type in ("bulletList", "orderedList"):
        lines = []
        for idx, item in enumerate(content, start=1):
            prefix = f"{idx}. " if node_type == "orderedList" else "- "
            lines.append(prefix + adf_to_text(item).strip())
        return "\n".join(lines) + "\n"
    if node_type == "listItem":
        return adf_to_text(content)
    if node_type == "codeBlock":
        code = adf_to_text(content).strip()
        return f"```\n{code}\n```\n"
    if node_type == "table":
        return adf_to_text(content) + "\n"
    if node_type == "tableRow":
        cells = [adf_to_text(cell).strip() for cell in content]
        return " | ".join(cells) + "\n"

    return adf_to_text(content)


def _field_text(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, str):
        return value
    if isinstance(value, dict):
        if "type" in value and value.get("type") == "doc":
            return adf_to_text(value).strip()
        if "content" in value:
            return adf_to_text(value).strip()
    return str(value)


def _get_issue(issue_key: str, extra_fields: str = "") -> dict[str, Any]:
    fields = (
        "summary,description,issuetype,status,priority,labels,parent,"
        "subtasks,issuelinks,comment"
    )
    if extra_fields:
        fields = f"{fields},{extra_fields}"

    response = requests.get(
        f"{_base_url()}/rest/api/3/issue/{issue_key}",
        params={"fields": fields},
        auth=_auth(),
        headers=_headers(),
        timeout=30,
    )
    response.raise_for_status()
    return response.json()


def _extract_acceptance_criteria(fields: dict[str, Any]) -> str:
    """Pull acceptance criteria from common Jira custom field names."""
    candidates = [
        "customfield_10026",  # common Jira default AC field
        "customfield_10016",  # alternate
        "acceptance_criteria",
    ]
    for key in candidates:
        if key in fields and fields[key]:
            return _field_text(fields[key])

    for key, value in fields.items():
        if key.startswith("customfield_") and value:
            text = _field_text(value).lower()
            if "acceptance" in text or "given" in text or "when" in text:
                return _field_text(value)
    return ""


def _format_linked_issues(issue_links: list[dict[str, Any]]) -> str:
    if not issue_links:
        return ""
    lines = ["## Linked Issues"]
    for link in issue_links:
        link_type = link.get("type", {}).get("name", "Related")
        for direction in ("inwardIssue", "outwardIssue"):
            linked = link.get(direction)
            if linked:
                key = linked.get("key", "")
                summary = linked.get("fields", {}).get("summary", "")
                lines.append(f"- [{link_type}] {key}: {summary}")
    return "\n".join(lines) + "\n"


def fetch_issue_requirements(issue_key: str, include_subtasks: bool = True) -> dict[str, str]:
    """
    Fetch a Jira issue and return structured requirement data.

    Returns dict with keys: issue_key, feature_name, requirements (markdown body).
    """
    if not jira_is_configured():
        raise RuntimeError(
            "Jira is not configured. Set JIRA_URL, JIRA_EMAIL, and JIRA_API_TOKEN in .env"
        )

    issue_key = issue_key.strip().upper()
    issue = _get_issue(issue_key)
    fields = issue.get("fields", {})
    summary = fields.get("summary", issue_key)
    description = _field_text(fields.get("description"))
    acceptance = _extract_acceptance_criteria(fields)
    issue_type = fields.get("issuetype", {}).get("name", "Unknown")
    status = fields.get("status", {}).get("name", "Unknown")
    priority = fields.get("priority", {}).get("name", "Unset")
    labels = ", ".join(fields.get("labels", []))
    parent = fields.get("parent", {})
    parent_key = parent.get("key", "") if parent else ""
    parent_summary = parent.get("fields", {}).get("summary", "") if parent else ""

    subtasks = fields.get("subtasks", [])
    subtask_sections: list[str] = []
    if subtasks:
        subtask_sections.append("## Sub-tasks")
        for sub in subtasks:
            sub_key = sub.get("key", "")
            sub_summary = sub.get("fields", {}).get("summary", "")
            subtask_sections.append(f"\n### {sub_key}: {sub_summary}")
            if include_subtasks and sub_key:
                try:
                    sub_issue = _get_issue(sub_key)
                    sub_fields = sub_issue.get("fields", {})
                    sub_desc = _field_text(sub_fields.get("description"))
                    sub_ac = _extract_acceptance_criteria(sub_fields)
                    if sub_desc:
                        subtask_sections.append(sub_desc)
                    if sub_ac:
                        subtask_sections.append(f"**Acceptance Criteria:**\n{sub_ac}")
                except requests.RequestException:
                    subtask_sections.append("(Could not fetch sub-task details)")

    comments = fields.get("comment", {}).get("comments", [])
    recent_comments = []
    for comment in comments[-5:]:
        author = comment.get("author", {}).get("displayName", "Unknown")
        body = _field_text(comment.get("body"))
        if body.strip():
            recent_comments.append(f"**{author}:** {body.strip()}")

    sections = [
        f"# {summary}",
        "",
        f"**Jira Issue:** {issue_key}",
        f"**Type:** {issue_type}",
        f"**Status:** {status}",
        f"**Priority:** {priority}",
    ]
    if labels:
        sections.append(f"**Labels:** {labels}")
    if parent_key:
        sections.append(f"**Parent:** {parent_key} — {parent_summary}")

    sections.extend(["", "## Description", description or "(No description provided)"])

    if acceptance:
        sections.extend(["", "## Acceptance Criteria", acceptance])

    if subtask_sections:
        sections.extend(["", *subtask_sections])

    linked = _format_linked_issues(fields.get("issuelinks", []))
    if linked.strip():
        sections.extend(["", linked.strip()])

    if recent_comments:
        sections.extend(["", "## Recent Comments", *recent_comments])

    requirements_md = "\n".join(sections).strip()

    return {
        "issue_key": issue_key,
        "feature_name": summary,
        "requirements": requirements_md,
    }
