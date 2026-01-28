"""
Label management for Hyperfocus attributes in Todoist.

This module handles creating, updating, and removing Hyperfocus labels
that allow filtering and sorting by urgency, section, and score.
"""

from dataclasses import dataclass
from typing import Optional

from todoist_api_python.api import TodoistAPI

from .hyperfocus import Urgency, HyperfocusSection


# Label color definitions (Todoist color names)
URGENCY_COLORS = {
    Urgency.MAXIMUM: "red",
    Urgency.HIGH: "orange",
    Urgency.MEDIUM: "yellow",
    Urgency.LOW: "lime_green",
    Urgency.NONE: "grey",
}

SECTION_COLORS = {
    HyperfocusSection.DO: "red",
    HyperfocusSection.QUEUE: "orange",
    HyperfocusSection.REVIEW: "yellow",
    HyperfocusSection.REVIEW_IGNORE: "grey",
    HyperfocusSection.NEW: "blue",
}

# Score colors (gradient from red to green)
SCORE_COLORS = {
    1: "red",
    2: "orange",
    3: "yellow",
    4: "lime_green",
    5: "green",
    6: "mint_green",
    7: "teal",
    8: "sky_blue",
}


@dataclass
class HyperfocusLabelSet:
    """Collection of all Hyperfocus labels."""

    urgency_labels: dict[str, str]  # label_name -> label_id
    section_labels: dict[str, str]
    score_labels: dict[str, str]

    def get_label_id(self, label_name: str) -> Optional[str]:
        """Get label ID by name."""
        return (
            self.urgency_labels.get(label_name)
            or self.section_labels.get(label_name)
            or self.score_labels.get(label_name)
        )


def get_all_hyperfocus_label_names() -> list[str]:
    """Get all possible Hyperfocus label names."""
    labels = []

    # Urgency labels
    for urgency in Urgency:
        labels.append(f"hf-urgency-{urgency.value.lower()}")

    # Section labels
    for section in HyperfocusSection:
        section_slug = section.value.lower().replace("/", "-")
        labels.append(f"hf-section-{section_slug}")

    # Score labels (1-8)
    for score in range(1, 9):
        labels.append(f"hf-score-{score}")

    return labels


def get_label_color(label_name: str) -> str:
    """Get the appropriate color for a Hyperfocus label."""
    if label_name.startswith("hf-urgency-"):
        urgency_value = label_name.replace("hf-urgency-", "").title()
        for urgency in Urgency:
            if urgency.value.lower() == urgency_value.lower():
                return URGENCY_COLORS.get(urgency, "grey")

    elif label_name.startswith("hf-section-"):
        section_slug = label_name.replace("hf-section-", "")
        for section in HyperfocusSection:
            if section.value.lower().replace("/", "-") == section_slug:
                return SECTION_COLORS.get(section, "grey")

    elif label_name.startswith("hf-score-"):
        try:
            score = int(label_name.replace("hf-score-", ""))
            return SCORE_COLORS.get(score, "grey")
        except ValueError:
            pass

    return "grey"


class LabelManager:
    """Manages Hyperfocus labels in Todoist."""

    def __init__(self, api: TodoistAPI):
        self.api = api
        self._label_cache: dict[str, str] = {}  # name -> id

    def refresh_cache(self) -> None:
        """Refresh the label cache from Todoist."""
        labels = self.api.get_labels()
        self._label_cache = {label.name: label.id for label in labels}

    def get_or_create_label(self, label_name: str) -> str:
        """
        Get a label ID, creating the label if it doesn't exist.

        Args:
            label_name: The label name

        Returns:
            The label ID
        """
        if not self._label_cache:
            self.refresh_cache()

        if label_name in self._label_cache:
            return self._label_cache[label_name]

        # Create the label
        color = get_label_color(label_name)
        label = self.api.add_label(name=label_name, color=color)
        self._label_cache[label_name] = label.id
        return label.id

    def ensure_all_labels_exist(self) -> HyperfocusLabelSet:
        """
        Ensure all Hyperfocus labels exist in Todoist.

        Returns:
            HyperfocusLabelSet with all label IDs
        """
        self.refresh_cache()

        urgency_labels = {}
        section_labels = {}
        score_labels = {}

        for label_name in get_all_hyperfocus_label_names():
            label_id = self.get_or_create_label(label_name)

            if label_name.startswith("hf-urgency-"):
                urgency_labels[label_name] = label_id
            elif label_name.startswith("hf-section-"):
                section_labels[label_name] = label_id
            elif label_name.startswith("hf-score-"):
                score_labels[label_name] = label_id

        return HyperfocusLabelSet(
            urgency_labels=urgency_labels,
            section_labels=section_labels,
            score_labels=score_labels,
        )

    def get_hyperfocus_labels_on_task(self, task_labels: list[str]) -> list[str]:
        """
        Filter task labels to only Hyperfocus labels.

        Args:
            task_labels: List of label names on a task

        Returns:
            List of Hyperfocus label names
        """
        hf_prefixes = ("hf-urgency-", "hf-section-", "hf-score-")
        return [label for label in task_labels if any(label.startswith(p) for p in hf_prefixes)]

    def remove_label_from_task(self, task_id: str, label_name: str) -> None:
        """Remove a specific label from a task."""
        # Get current task labels
        task = self.api.get_task(task_id)
        current_labels = [l for l in task.labels if l != label_name]
        self.api.update_task(task_id, labels=current_labels)
