"""
Hyperfocusist - A Todoist extension for Hyperfocus-based task prioritization.

This extension adds a meta layer to Todoist tasks with:
- Urgency: Calculated from due date (Maximum, High, Medium, Low, None)
- Section: Calculated from Priority + Urgency (DO, Queue, Review, Review/Ignore, New)
- Score: A 1-8 ranking within each section for fine-grained sorting
"""

__version__ = "0.1.0"

from .hyperfocus import (
    Urgency,
    HyperfocusSection,
    calculate_urgency,
    calculate_section,
    calculate_score,
    HyperfocusResult,
)
from .client import TodoistHyperfocusClient

__all__ = [
    "Urgency",
    "HyperfocusSection",
    "calculate_urgency",
    "calculate_section",
    "calculate_score",
    "HyperfocusResult",
    "TodoistHyperfocusClient",
]
