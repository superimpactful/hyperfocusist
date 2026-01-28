"""
Todoist Hyperfocus client for syncing tasks with Hyperfocus attributes.

This client handles:
- Fetching all tasks from Todoist
- Calculating Hyperfocus attributes (urgency, section, score)
- Applying/updating labels on tasks
- Tracking changes and updating when needed
"""

import hashlib
import json
import os
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Optional

from todoist_api_python.api import TodoistAPI
from todoist_api_python.models import Task

from .hyperfocus import (
    HyperfocusResult,
    calculate_hyperfocus,
)
from .labels import LabelManager, get_all_hyperfocus_label_names


@dataclass
class TaskState:
    """Tracked state of a task for change detection."""

    task_id: str
    priority: int
    due_date: Optional[str]
    hyperfocus_hash: str

    @staticmethod
    def compute_hash(priority: int, due_date: Optional[str]) -> str:
        """Compute a hash of the relevant fields for change detection."""
        data = f"{priority}:{due_date or 'none'}"
        return hashlib.md5(data.encode()).hexdigest()


@dataclass
class SyncResult:
    """Result of a sync operation."""

    total_tasks: int
    updated_tasks: int
    new_tasks: int
    unchanged_tasks: int
    errors: list[str] = field(default_factory=list)

    @property
    def summary(self) -> str:
        """Human-readable summary of sync results."""
        return (
            f"Synced {self.total_tasks} tasks: "
            f"{self.new_tasks} new, {self.updated_tasks} updated, "
            f"{self.unchanged_tasks} unchanged"
        )


class TodoistHyperfocusClient:
    """
    Client for managing Hyperfocus attributes on Todoist tasks.

    Usage:
        client = TodoistHyperfocusClient(api_token="your_token")
        result = client.sync_all_tasks()
        print(result.summary)
    """

    def __init__(
        self,
        api_token: Optional[str] = None,
        state_file: Optional[Path] = None,
    ):
        """
        Initialize the Hyperfocus client.

        Args:
            api_token: Todoist API token. If not provided, reads from
                       TODOIST_API_TOKEN environment variable.
            state_file: Path to store task state for change detection.
                       Defaults to ~/.hyperfocusist/state.json
        """
        self.api_token = api_token or os.environ.get("TODOIST_API_TOKEN")
        if not self.api_token:
            raise ValueError(
                "Todoist API token required. Set TODOIST_API_TOKEN environment "
                "variable or pass api_token parameter."
            )

        self.api = TodoistAPI(self.api_token)
        self.label_manager = LabelManager(self.api)

        # State file for tracking task changes
        if state_file is None:
            state_dir = Path.home() / ".hyperfocusist"
            state_dir.mkdir(exist_ok=True)
            state_file = state_dir / "state.json"
        self.state_file = state_file

        self._task_states: dict[str, TaskState] = {}
        self._load_state()

    def _load_state(self) -> None:
        """Load saved task states from disk."""
        if self.state_file.exists():
            try:
                with open(self.state_file) as f:
                    data = json.load(f)
                    self._task_states = {
                        task_id: TaskState(**state)
                        for task_id, state in data.items()
                    }
            except (json.JSONDecodeError, KeyError):
                self._task_states = {}

    def _save_state(self) -> None:
        """Save task states to disk."""
        data = {
            task_id: {
                "task_id": state.task_id,
                "priority": state.priority,
                "due_date": state.due_date,
                "hyperfocus_hash": state.hyperfocus_hash,
            }
            for task_id, state in self._task_states.items()
        }
        with open(self.state_file, "w") as f:
            json.dump(data, f, indent=2)

    def _get_due_date_string(self, task: Task) -> Optional[str]:
        """Extract due date string from a task."""
        if task.due is None:
            return None
        return task.due.date

    def _task_needs_update(self, task: Task) -> bool:
        """Check if a task's Hyperfocus labels need updating."""
        task_id = task.id
        current_hash = TaskState.compute_hash(
            task.priority,
            self._get_due_date_string(task),
        )

        if task_id not in self._task_states:
            return True

        return self._task_states[task_id].hyperfocus_hash != current_hash

    def _update_task_state(self, task: Task) -> None:
        """Update stored state for a task."""
        due_date = self._get_due_date_string(task)
        self._task_states[task.id] = TaskState(
            task_id=task.id,
            priority=task.priority,
            due_date=due_date,
            hyperfocus_hash=TaskState.compute_hash(task.priority, due_date),
        )

    def calculate_task_hyperfocus(self, task: Task) -> HyperfocusResult:
        """
        Calculate Hyperfocus attributes for a task.

        Args:
            task: Todoist task object

        Returns:
            HyperfocusResult with urgency, section, and score
        """
        due_date = self._get_due_date_string(task)
        return calculate_hyperfocus(
            task_id=task.id,
            task_content=task.content,
            priority=task.priority,
            due_date=due_date,
        )

    def update_task_labels(
        self,
        task: Task,
        hyperfocus: HyperfocusResult,
        dry_run: bool = False,
    ) -> bool:
        """
        Update a task's labels with Hyperfocus attributes.

        Args:
            task: Todoist task object
            hyperfocus: Calculated Hyperfocus result
            dry_run: If True, don't actually update the task

        Returns:
            True if labels were changed, False otherwise
        """
        # Get current labels
        current_labels = set(task.labels)

        # Get current Hyperfocus labels on the task
        hf_labels = self.label_manager.get_hyperfocus_labels_on_task(list(current_labels))

        # Calculate new Hyperfocus labels
        new_hf_labels = set(hyperfocus.all_labels)

        # Remove old Hyperfocus labels
        labels_to_remove = set(hf_labels) - new_hf_labels
        labels_to_add = new_hf_labels - set(hf_labels)

        if not labels_to_remove and not labels_to_add:
            return False  # No changes needed

        # Build new label set
        new_labels = list((current_labels - labels_to_remove) | labels_to_add)

        if not dry_run:
            self.api.update_task(task.id, labels=new_labels)

        return True

    def sync_task(self, task: Task, force: bool = False, dry_run: bool = False) -> bool:
        """
        Sync Hyperfocus attributes for a single task.

        Args:
            task: Todoist task object
            force: If True, update even if no changes detected
            dry_run: If True, don't actually update the task

        Returns:
            True if task was updated, False otherwise
        """
        # Check if update is needed
        if not force and not self._task_needs_update(task):
            return False

        # Calculate Hyperfocus attributes
        hyperfocus = self.calculate_task_hyperfocus(task)

        # Ensure required labels exist
        for label_name in hyperfocus.all_labels:
            self.label_manager.get_or_create_label(label_name)

        # Update task labels
        updated = self.update_task_labels(task, hyperfocus, dry_run=dry_run)

        # Update stored state
        if not dry_run:
            self._update_task_state(task)

        return updated

    def sync_all_tasks(
        self,
        force: bool = False,
        dry_run: bool = False,
        project_id: Optional[str] = None,
    ) -> SyncResult:
        """
        Sync Hyperfocus attributes for all tasks.

        Args:
            force: If True, update all tasks regardless of changes
            dry_run: If True, don't actually update tasks
            project_id: If provided, only sync tasks in this project

        Returns:
            SyncResult with statistics about the sync operation
        """
        result = SyncResult(
            total_tasks=0,
            updated_tasks=0,
            new_tasks=0,
            unchanged_tasks=0,
        )

        # Ensure all labels exist
        self.label_manager.ensure_all_labels_exist()

        # Fetch all tasks
        if project_id:
            tasks = self.api.get_tasks(project_id=project_id)
        else:
            tasks = self.api.get_tasks()

        result.total_tasks = len(tasks)

        for task in tasks:
            try:
                is_new = task.id not in self._task_states
                updated = self.sync_task(task, force=force, dry_run=dry_run)

                if updated:
                    if is_new:
                        result.new_tasks += 1
                    else:
                        result.updated_tasks += 1
                else:
                    result.unchanged_tasks += 1

            except Exception as e:
                result.errors.append(f"Error syncing task {task.id}: {e}")

        # Save state
        if not dry_run:
            self._save_state()

        return result

    def get_tasks_by_section(
        self,
        section: str,
    ) -> list[tuple[Task, HyperfocusResult]]:
        """
        Get all tasks in a specific Hyperfocus section.

        Args:
            section: Section name (DO, Queue, Review, Review/Ignore, New)

        Returns:
            List of (task, hyperfocus_result) tuples sorted by score
        """
        tasks = self.api.get_tasks()
        results = []

        for task in tasks:
            hyperfocus = self.calculate_task_hyperfocus(task)
            if hyperfocus.section.value == section:
                results.append((task, hyperfocus))

        # Sort by score (lower = higher priority)
        results.sort(key=lambda x: x[1].score)
        return results

    def get_top_tasks(self, limit: int = 10) -> list[tuple[Task, HyperfocusResult]]:
        """
        Get the top priority tasks across all sections.

        Tasks are sorted by:
        1. Section priority (DO > Queue > Review > Review/Ignore > New)
        2. Score within section

        Args:
            limit: Maximum number of tasks to return

        Returns:
            List of (task, hyperfocus_result) tuples
        """
        section_order = {
            "DO": 0,
            "Queue": 1,
            "Review": 2,
            "Review/Ignore": 3,
            "New": 4,
        }

        tasks = self.api.get_tasks()
        results = []

        for task in tasks:
            hyperfocus = self.calculate_task_hyperfocus(task)
            results.append((task, hyperfocus))

        # Sort by section priority, then by score
        results.sort(
            key=lambda x: (
                section_order.get(x[1].section.value, 99),
                x[1].score,
            )
        )

        return results[:limit]

    def clear_all_hyperfocus_labels(self, dry_run: bool = False) -> int:
        """
        Remove all Hyperfocus labels from all tasks.

        Args:
            dry_run: If True, don't actually remove labels

        Returns:
            Number of tasks modified
        """
        hf_label_names = set(get_all_hyperfocus_label_names())
        tasks = self.api.get_tasks()
        modified = 0

        for task in tasks:
            current_labels = set(task.labels)
            hf_on_task = current_labels & hf_label_names

            if hf_on_task:
                new_labels = list(current_labels - hf_on_task)
                if not dry_run:
                    self.api.update_task(task.id, labels=new_labels)
                modified += 1

        # Clear state
        if not dry_run:
            self._task_states = {}
            self._save_state()

        return modified
