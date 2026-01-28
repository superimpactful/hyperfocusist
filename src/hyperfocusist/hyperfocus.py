"""
Core Hyperfocus calculation logic.

This module implements the enhanced Eisenhower matrix with:
- Urgency levels based on due date proximity
- Sections based on Priority + Urgency combinations
- Scores (1-8) for fine-grained sorting within sections
"""

from dataclasses import dataclass
from datetime import date, datetime
from enum import Enum
from typing import Optional


class Urgency(Enum):
    """Urgency levels based on due date proximity."""

    MAXIMUM = "Maximum"  # Past or today
    HIGH = "High"  # 1-7 days
    MEDIUM = "Medium"  # 8-14 days
    LOW = "Low"  # 15-30 days
    NONE = "None"  # 30+ days or no due date


class HyperfocusSection(Enum):
    """
    Hyperfocus sections based on Priority + Urgency.

    - DO: High priority + High/Maximum urgency (act now)
    - QUEUE: High priority + Low urgency (schedule for later)
    - REVIEW: Low priority + High urgency (delegate or reconsider)
    - REVIEW_IGNORE: Low priority + Low urgency (eliminate or defer)
    - NEW: Unprocessed tasks
    """

    DO = "DO"
    QUEUE = "Queue"
    REVIEW = "Review"
    REVIEW_IGNORE = "Review/Ignore"
    NEW = "New"


class TodoistPriority(Enum):
    """
    Todoist priority levels.

    Note: Todoist uses inverted priority values:
    - p1 (priority=4) = Top Priority (Red)
    - p2 (priority=3) = High Priority (Orange)
    - p3 (priority=2) = Medium Priority (Blue)
    - p4 (priority=1) = Low Priority (No color, default)
    """

    TOP = 4  # p1 - Red
    HIGH = 3  # p2 - Orange
    MEDIUM = 2  # p3 - Blue
    LOW = 1  # p4 - Default/No color


@dataclass
class HyperfocusResult:
    """Result of Hyperfocus calculation for a task."""

    urgency: Urgency
    section: HyperfocusSection
    score: int
    task_id: str
    task_content: str

    @property
    def urgency_label(self) -> str:
        """Label name for urgency."""
        return f"hf-urgency-{self.urgency.value.lower()}"

    @property
    def section_label(self) -> str:
        """Label name for section."""
        section_slug = self.section.value.lower().replace("/", "-")
        return f"hf-section-{section_slug}"

    @property
    def score_label(self) -> str:
        """Label name for score."""
        return f"hf-score-{self.score}"

    @property
    def all_labels(self) -> list[str]:
        """All Hyperfocus labels for this task."""
        return [self.urgency_label, self.section_label, self.score_label]


def calculate_urgency(due_date: Optional[date | datetime | str]) -> Urgency:
    """
    Calculate urgency based on due date proximity.

    Args:
        due_date: The task's due date (can be date, datetime, or ISO string)

    Returns:
        Urgency level based on days until due
    """
    if due_date is None:
        return Urgency.NONE

    # Parse date if string
    if isinstance(due_date, str):
        # Handle both date-only and datetime formats
        try:
            if "T" in due_date:
                due_date = datetime.fromisoformat(due_date.replace("Z", "+00:00")).date()
            else:
                due_date = date.fromisoformat(due_date)
        except ValueError:
            return Urgency.NONE

    # Convert datetime to date if needed
    if isinstance(due_date, datetime):
        due_date = due_date.date()

    today = date.today()
    days_until_due = (due_date - today).days

    if days_until_due <= 0:
        return Urgency.MAXIMUM
    elif days_until_due <= 7:
        return Urgency.HIGH
    elif days_until_due <= 14:
        return Urgency.MEDIUM
    elif days_until_due <= 30:
        return Urgency.LOW
    else:
        return Urgency.NONE


def _is_high_priority(priority: int) -> bool:
    """Check if priority is Top or High (p1 or p2 in Todoist)."""
    return priority in (TodoistPriority.TOP.value, TodoistPriority.HIGH.value)


def _is_low_priority(priority: int) -> bool:
    """Check if priority is Medium or Low (p3 or p4 in Todoist)."""
    return priority in (TodoistPriority.MEDIUM.value, TodoistPriority.LOW.value)


def _is_high_urgency(urgency: Urgency) -> bool:
    """Check if urgency is Maximum or High."""
    return urgency in (Urgency.MAXIMUM, Urgency.HIGH)


def _is_low_urgency(urgency: Urgency) -> bool:
    """Check if urgency is Medium, Low, or None."""
    return urgency in (Urgency.MEDIUM, Urgency.LOW, Urgency.NONE)


def calculate_section(priority: int, urgency: Urgency) -> HyperfocusSection:
    """
    Calculate Hyperfocus section based on priority and urgency.

    Sections:
    - DO: High/Top Priority + High/Maximum Urgency
    - Queue: High/Top Priority + Medium/Low/None Urgency
    - Review: Medium/Low Priority + High/Maximum Urgency
    - Review/Ignore: Medium/Low Priority + Medium/Low/None Urgency
    - New: No Priority AND No Urgency (both unset)

    Args:
        priority: Todoist priority value (1-4, where 4 is highest)
        urgency: Calculated urgency level

    Returns:
        Appropriate Hyperfocus section
    """
    # Default priority in Todoist is 1 (p4)
    # "New" section is for truly unprocessed tasks - default priority and no due date
    if priority == TodoistPriority.LOW.value and urgency == Urgency.NONE:
        return HyperfocusSection.NEW

    # DO: High priority + High urgency
    if _is_high_priority(priority) and _is_high_urgency(urgency):
        return HyperfocusSection.DO

    # Queue: High priority + Low urgency
    if _is_high_priority(priority) and _is_low_urgency(urgency):
        return HyperfocusSection.QUEUE

    # Review: Low priority + High urgency
    if _is_low_priority(priority) and _is_high_urgency(urgency):
        return HyperfocusSection.REVIEW

    # Review/Ignore: Low priority + Low urgency
    if _is_low_priority(priority) and _is_low_urgency(urgency):
        return HyperfocusSection.REVIEW_IGNORE

    # Fallback to New (shouldn't happen with valid inputs)
    return HyperfocusSection.NEW


def calculate_score(priority: int, urgency: Urgency, section: HyperfocusSection) -> int:
    """
    Calculate Hyperfocus score (1-8) within a section.

    Lower scores = higher priority within the section.

    DO Section (scores 1-6):
        - Maximum + Top = 1
        - Maximum + High = 2
        - High + Top = 3
        - High + High = 4
        - Medium + Top = 5
        - Medium + High = 6

    Queue Section (scores 1-4):
        - Low + Top = 1
        - Low + High = 2
        - None + Top = 3
        - None + High = 4

    Review Section (scores 1-2):
        - Maximum/High + Medium = 1
        - Maximum/High + Low = 2

    Review/Ignore Section (scores 3-8):
        - Medium + Medium = 3
        - Medium + Low = 4
        - Low + Medium = 5
        - Low + Low = 6
        - None + Medium = 7
        - None + Low = 8

    Args:
        priority: Todoist priority value (1-4)
        urgency: Calculated urgency level
        section: Calculated Hyperfocus section

    Returns:
        Score from 1-8 (lower = higher priority within section)
    """
    if section == HyperfocusSection.DO:
        score_map = {
            (Urgency.MAXIMUM, TodoistPriority.TOP.value): 1,
            (Urgency.MAXIMUM, TodoistPriority.HIGH.value): 2,
            (Urgency.HIGH, TodoistPriority.TOP.value): 3,
            (Urgency.HIGH, TodoistPriority.HIGH.value): 4,
            (Urgency.MEDIUM, TodoistPriority.TOP.value): 5,
            (Urgency.MEDIUM, TodoistPriority.HIGH.value): 6,
        }
        return score_map.get((urgency, priority), 6)

    elif section == HyperfocusSection.QUEUE:
        score_map = {
            (Urgency.LOW, TodoistPriority.TOP.value): 1,
            (Urgency.LOW, TodoistPriority.HIGH.value): 2,
            (Urgency.NONE, TodoistPriority.TOP.value): 3,
            (Urgency.NONE, TodoistPriority.HIGH.value): 4,
        }
        return score_map.get((urgency, priority), 4)

    elif section == HyperfocusSection.REVIEW:
        score_map = {
            (Urgency.MAXIMUM, TodoistPriority.MEDIUM.value): 1,
            (Urgency.MAXIMUM, TodoistPriority.LOW.value): 2,
            (Urgency.HIGH, TodoistPriority.MEDIUM.value): 1,
            (Urgency.HIGH, TodoistPriority.LOW.value): 2,
        }
        return score_map.get((urgency, priority), 2)

    elif section == HyperfocusSection.REVIEW_IGNORE:
        score_map = {
            (Urgency.MEDIUM, TodoistPriority.MEDIUM.value): 3,
            (Urgency.MEDIUM, TodoistPriority.LOW.value): 4,
            (Urgency.LOW, TodoistPriority.MEDIUM.value): 5,
            (Urgency.LOW, TodoistPriority.LOW.value): 6,
            (Urgency.NONE, TodoistPriority.MEDIUM.value): 7,
            (Urgency.NONE, TodoistPriority.LOW.value): 8,
        }
        return score_map.get((urgency, priority), 8)

    # NEW section - no scoring needed
    return 0


def calculate_hyperfocus(
    task_id: str,
    task_content: str,
    priority: int,
    due_date: Optional[date | datetime | str],
) -> HyperfocusResult:
    """
    Calculate complete Hyperfocus attributes for a task.

    Args:
        task_id: Todoist task ID
        task_content: Task content/title
        priority: Todoist priority value (1-4)
        due_date: Task due date

    Returns:
        HyperfocusResult with urgency, section, and score
    """
    urgency = calculate_urgency(due_date)
    section = calculate_section(priority, urgency)
    score = calculate_score(priority, urgency, section)

    return HyperfocusResult(
        urgency=urgency,
        section=section,
        score=score,
        task_id=task_id,
        task_content=task_content,
    )
