"""Tests for Hyperfocus calculation logic."""

from datetime import date, timedelta

import pytest

from hyperfocusist.hyperfocus import (
    Urgency,
    HyperfocusSection,
    TodoistPriority,
    calculate_urgency,
    calculate_section,
    calculate_score,
    calculate_hyperfocus,
)


class TestCalculateUrgency:
    """Tests for urgency calculation based on due date."""

    def test_no_due_date_returns_none(self):
        assert calculate_urgency(None) == Urgency.NONE

    def test_past_date_returns_maximum(self):
        past = date.today() - timedelta(days=1)
        assert calculate_urgency(past) == Urgency.MAXIMUM

    def test_today_returns_maximum(self):
        assert calculate_urgency(date.today()) == Urgency.MAXIMUM

    def test_tomorrow_returns_high(self):
        tomorrow = date.today() + timedelta(days=1)
        assert calculate_urgency(tomorrow) == Urgency.HIGH

    def test_7_days_returns_high(self):
        future = date.today() + timedelta(days=7)
        assert calculate_urgency(future) == Urgency.HIGH

    def test_8_days_returns_medium(self):
        future = date.today() + timedelta(days=8)
        assert calculate_urgency(future) == Urgency.MEDIUM

    def test_14_days_returns_medium(self):
        future = date.today() + timedelta(days=14)
        assert calculate_urgency(future) == Urgency.MEDIUM

    def test_15_days_returns_low(self):
        future = date.today() + timedelta(days=15)
        assert calculate_urgency(future) == Urgency.LOW

    def test_30_days_returns_low(self):
        future = date.today() + timedelta(days=30)
        assert calculate_urgency(future) == Urgency.LOW

    def test_31_days_returns_none(self):
        future = date.today() + timedelta(days=31)
        assert calculate_urgency(future) == Urgency.NONE

    def test_string_date_format(self):
        today_str = date.today().isoformat()
        assert calculate_urgency(today_str) == Urgency.MAXIMUM

    def test_datetime_string_with_time(self):
        today_str = f"{date.today().isoformat()}T10:00:00"
        assert calculate_urgency(today_str) == Urgency.MAXIMUM

    def test_invalid_string_returns_none(self):
        assert calculate_urgency("invalid") == Urgency.NONE


class TestCalculateSection:
    """Tests for section calculation based on priority and urgency."""

    def test_do_section_top_priority_maximum_urgency(self):
        section = calculate_section(TodoistPriority.TOP.value, Urgency.MAXIMUM)
        assert section == HyperfocusSection.DO

    def test_do_section_high_priority_high_urgency(self):
        section = calculate_section(TodoistPriority.HIGH.value, Urgency.HIGH)
        assert section == HyperfocusSection.DO

    def test_queue_section_top_priority_medium_urgency(self):
        section = calculate_section(TodoistPriority.TOP.value, Urgency.MEDIUM)
        assert section == HyperfocusSection.QUEUE

    def test_queue_section_high_priority_none_urgency(self):
        section = calculate_section(TodoistPriority.HIGH.value, Urgency.NONE)
        assert section == HyperfocusSection.QUEUE

    def test_review_section_medium_priority_maximum_urgency(self):
        section = calculate_section(TodoistPriority.MEDIUM.value, Urgency.MAXIMUM)
        assert section == HyperfocusSection.REVIEW

    def test_review_section_low_priority_high_urgency(self):
        section = calculate_section(TodoistPriority.LOW.value, Urgency.HIGH)
        assert section == HyperfocusSection.REVIEW

    def test_review_ignore_section_medium_priority_medium_urgency(self):
        section = calculate_section(TodoistPriority.MEDIUM.value, Urgency.MEDIUM)
        assert section == HyperfocusSection.REVIEW_IGNORE

    def test_review_ignore_section_low_priority_low_urgency(self):
        section = calculate_section(TodoistPriority.LOW.value, Urgency.LOW)
        assert section == HyperfocusSection.REVIEW_IGNORE

    def test_new_section_default_priority_no_urgency(self):
        # Default priority (1/p4) with no due date
        section = calculate_section(TodoistPriority.LOW.value, Urgency.NONE)
        assert section == HyperfocusSection.NEW


class TestCalculateScore:
    """Tests for score calculation within sections."""

    def test_do_section_scores(self):
        # Maximum urgency + Top priority = 1
        score = calculate_score(
            TodoistPriority.TOP.value, Urgency.MAXIMUM, HyperfocusSection.DO
        )
        assert score == 1

        # Maximum urgency + High priority = 2
        score = calculate_score(
            TodoistPriority.HIGH.value, Urgency.MAXIMUM, HyperfocusSection.DO
        )
        assert score == 2

        # High urgency + Top priority = 3
        score = calculate_score(
            TodoistPriority.TOP.value, Urgency.HIGH, HyperfocusSection.DO
        )
        assert score == 3

        # High urgency + High priority = 4
        score = calculate_score(
            TodoistPriority.HIGH.value, Urgency.HIGH, HyperfocusSection.DO
        )
        assert score == 4

    def test_queue_section_scores(self):
        # Low urgency + Top priority = 1
        score = calculate_score(
            TodoistPriority.TOP.value, Urgency.LOW, HyperfocusSection.QUEUE
        )
        assert score == 1

        # None urgency + High priority = 4
        score = calculate_score(
            TodoistPriority.HIGH.value, Urgency.NONE, HyperfocusSection.QUEUE
        )
        assert score == 4

    def test_review_section_scores(self):
        # Maximum/High urgency + Medium priority = 1
        score = calculate_score(
            TodoistPriority.MEDIUM.value, Urgency.MAXIMUM, HyperfocusSection.REVIEW
        )
        assert score == 1

        # Maximum/High urgency + Low priority = 2
        score = calculate_score(
            TodoistPriority.LOW.value, Urgency.HIGH, HyperfocusSection.REVIEW
        )
        assert score == 2

    def test_review_ignore_section_scores(self):
        # Medium urgency + Medium priority = 3
        score = calculate_score(
            TodoistPriority.MEDIUM.value, Urgency.MEDIUM, HyperfocusSection.REVIEW_IGNORE
        )
        assert score == 3

        # None urgency + Low priority = 8
        score = calculate_score(
            TodoistPriority.LOW.value, Urgency.NONE, HyperfocusSection.REVIEW_IGNORE
        )
        assert score == 8

    def test_new_section_score_is_zero(self):
        score = calculate_score(
            TodoistPriority.LOW.value, Urgency.NONE, HyperfocusSection.NEW
        )
        assert score == 0


class TestCalculateHyperfocus:
    """Tests for the complete hyperfocus calculation."""

    def test_complete_calculation(self):
        result = calculate_hyperfocus(
            task_id="123",
            task_content="Test task",
            priority=TodoistPriority.TOP.value,
            due_date=date.today(),
        )

        assert result.task_id == "123"
        assert result.task_content == "Test task"
        assert result.urgency == Urgency.MAXIMUM
        assert result.section == HyperfocusSection.DO
        assert result.score == 1

    def test_label_generation(self):
        result = calculate_hyperfocus(
            task_id="123",
            task_content="Test",
            priority=TodoistPriority.TOP.value,
            due_date=date.today(),
        )

        assert result.urgency_label == "hf-urgency-maximum"
        assert result.section_label == "hf-section-do"
        assert result.score_label == "hf-score-1"
        assert set(result.all_labels) == {
            "hf-urgency-maximum",
            "hf-section-do",
            "hf-score-1",
        }

    def test_review_ignore_section_label(self):
        result = calculate_hyperfocus(
            task_id="123",
            task_content="Test",
            priority=TodoistPriority.MEDIUM.value,
            due_date=date.today() + timedelta(days=10),
        )

        assert result.section == HyperfocusSection.REVIEW_IGNORE
        assert result.section_label == "hf-section-review-ignore"
