"""
Question Bank Loader — Loads YAML question files and provides
a structured interface for the interviewer and generator.

The question bank is a collection of YAML files in the questions/ directory.
Each file defines a category with one or more questions. Questions can have
dependencies (show only if a previous answer matches) and can be marked as
required or optional.

Key Concepts:
-------------
- Question: A single prompt with a unique ID, text, type, and choices.
- Category: A logical group of questions (e.g., hardware, communication).
- Dependency: A question is only shown if a previous answer matches
  one of the values in depends_on.
- feeds_into: Which prompt templates this question's answer populates.
- show_if: Category-level condition — only load this category if
  a previous answer matches.

The loader resolves dependencies and conditions at load time, producing
a flat list of questions in the order they should be asked.
"""

import os
from pathlib import Path
from typing import Any

import yaml
from dataclasses import dataclass, field


# ─── Data Classes �─────────────────────────────────────────────────────────────


@dataclass
class Choice:
    """A single answer choice for a question."""
    value: str
    label: str
    hint: str = ""


@dataclass
class Question:
    """A single question in the interview."""
    id: str
    text: str
    type: str  # single_choice, multi_choice, boolean, free_text
    required: bool = True
    default: Any = None
    hint: str = ""
    choices: list[Choice] = field(default_factory=list)
    depends_on: dict[str, list[str]] = field(default_factory=dict)
    feeds_into: list[str] = field(default_factory=list)
    category: str = ""
    category_label: str = ""


@dataclass
class QuestionCategory:
    """A category of related questions."""
    name: str
    label: str
    description: str
    questions: list[Question] = field(default_factory=list)
    show_if: dict[str, list[str]] = field(default_factory=dict)


# ─── Loader ────────────────────────────────────────────────────────────────────


class QuestionBank:
    """
    Loads all question YAML files from a directory and provides
    methods to iterate questions in order, respecting dependencies.

    Usage:
        bank = QuestionBank("questions/")
        for category in bank.categories:
            print(f"\n=== {category.label} ===")
            for q in category.questions:
                print(f"  {q.id}: {q.text}")
    """

    def __init__(self, questions_dir: str = "questions"):
        self.questions_dir = Path(questions_dir)
        self.categories: list[QuestionCategory] = []
        self._all_questions: dict[str, Question] = {}
        self._load()

    def _load(self) -> None:
        """Load all YAML files in the questions directory, sorted by filename."""
        yaml_files = sorted(self.questions_dir.glob("*.yaml"))
        for yaml_file in yaml_files:
            with open(yaml_file, "r", encoding="utf-8") as f:
                data = yaml.safe_load(f)
            if data is None:
                continue
            category = self._parse_category(data)
            self.categories.append(category)
            for q in category.questions:
                self._all_questions[q.id] = q

    def _parse_category(self, data: dict) -> QuestionCategory:
        """Parse a YAML dict into a QuestionCategory object."""
        category = QuestionCategory(
            name=data.get("category", "unknown"),
            label=data.get("label", data.get("category", "Unknown")),
            description=data.get("description", ""),
            show_if=data.get("show_if", {}),
        )
        for q_data in data.get("questions", []):
            question = self._parse_question(q_data, category.name, category.label)
            category.questions.append(question)
            self._all_questions[question.id] = question
        return category

    def _parse_question(self, data: dict, category_name: str, category_label: str) -> Question:
        """Parse a single question dict into a Question object."""
        choices = []
        for c in data.get("choices", []):
            choices.append(Choice(
                value=c["value"],
                label=c.get("label", c["value"]),
                hint=c.get("hint", ""),
            ))
        return Question(
            id=data["id"],
            text=data["text"],
            type=data["type"],
            required=data.get("required", True),
            default=data.get("default"),
            hint=data.get("hint", ""),
            choices=choices,
            depends_on=data.get("depends_on", {}),
            feeds_into=data.get("feeds_into", []),
            category=category_name,
            category_label=category_label,
        )

    def get_question(self, question_id: str) -> Question | None:
        """Get a question by ID."""
        return self._all_questions.get(question_id)

    def should_show_question(self, question: Question, answers: dict) -> bool:
        """
        Check if a question should be shown based on current answers.

        A question is shown if ALL of its dependency conditions are met.
        Each dependency is: {answer_id: [allowed_values]}
        The question is shown only if answers[answer_id] is in allowed_values.
        """
        for dep_id, allowed_values in question.depends_on.items():
            current = answers.get(dep_id)
            # For multi_choice, the answer is a list — check intersection
            if isinstance(current, list):
                if not any(v in allowed_values for v in current):
                    return False
            else:
                if current not in allowed_values:
                    return False
        return True

    def should_show_category(self, category: QuestionCategory, answers: dict) -> bool:
        """
        Check if an entire category should be shown based on show_if conditions.
        If no show_if is defined, the category is always shown.
        """
        if not category.show_if:
            return True
        for answer_id, required_values in category.show_if.items():
            current = answers.get(answer_id)
            if isinstance(current, list):
                if not any(v in required_values for v in current):
                    return False
            else:
                if current not in required_values:
                    return False
        return True

    def get_visible_questions(self, answers: dict) -> list[Question]:
        """
        Get all questions that should be shown given the current answers.
        Respects both category-level show_if and question-level depends_on.
        """
        visible = []
        for category in self.categories:
            if not self.should_show_category(category, answers):
                continue
            for question in category.questions:
                if self.should_show_question(question, answers):
                    visible.append(question)
        return visible

    def get_total_count(self) -> int:
        """Total number of questions across all categories (ignoring dependencies)."""
        return sum(len(c.questions) for c in self.categories)

    def get_feeds_into_map(self) -> dict[str, list[str]]:
        """
        Build a reverse map: template_id -> list of question IDs that feed into it.
        Used by the generator to know which answers to inject into each template.
        """
        feeds_map: dict[str, list[str]] = {}
        for q in self._all_questions.values():
            for target in q.feeds_into:
                if target == "all":
                    # Special: feeds into ALL templates
                    feeds_map.setdefault("_all", []).append(q.id)
                else:
                    feeds_map.setdefault(target, []).append(q.id)
        return feeds_map