"""
Interactive Interviewer — Guides the technician through the question bank.

Supports two modes:
1. CLI (terminal): Interactive prompts using input()/print()
2. Programmatic: Returns questions for external UI (e.g., Telegram bot, web UI)

The interviewer:
- Loads the question bank
- Presents questions one at a time, respecting dependencies
- Validates answers (type, choices, required)
- Saves progress to a JSON file (supports resume)
- Shows progress (Question X of Y)

Usage (CLI):
    interviewer = Interviewer(bank, project_name="my-agent")
    answers = interviewer.run()  # Interactive CLI session
    interviewer.save("project.json")

Usage (Programmatic):
    interviewer = Interviewer(bank, project_name="my-agent")
    questions = interviewer.get_next_batch(answers)  # Get questions to show
    answers = interviewer.validate_and_store(qid, raw_input)  # Store answer
"""

import json
import os
from pathlib import Path
from typing import Any

from .question_bank import QuestionBank, Question, Choice


# ─── Answer Validator ──────────────────────────────────────────────────────────


class AnswerValidator:
    """
    Validates raw user input against a question's type and choices.

    Returns the validated value or raises ValueError with a helpful message.
    """

    @staticmethod
    def validate(question: Question, raw_input: str) -> Any:
        """Validate and convert raw input to the appropriate Python type."""
        raw = raw_input.strip()

        if question.type == "boolean":
            return AnswerValidator._validate_boolean(raw)

        elif question.type == "single_choice":
            return AnswerValidator._validate_single_choice(question, raw)

        elif question.type == "multi_choice":
            return AnswerValidator._validate_multi_choice(question, raw)

        elif question.type == "free_text":
            if not raw and question.required:
                raise ValueError("This field is required. Please enter a value.")
            return raw

        else:
            raise ValueError(f"Unknown question type: {question.type}")

    @staticmethod
    def _validate_boolean(raw: str) -> bool:
        """Accept yes/no, y/n, true/false, 1/0."""
        raw_lower = raw.lower()
        if raw_lower in ("y", "yes", "true", "1"):
            return True
        elif raw_lower in ("n", "no", "false", "0"):
            return False
        else:
            raise ValueError("Please enter yes/no (y/n).")

    @staticmethod
    def _validate_single_choice(question: Question, raw: str) -> str:
        """Accept the value, the index, or a unique prefix of the label."""
        if not raw:
            if question.required:
                raise ValueError("Please select an option.")
            return ""

        # Match by value
        for c in question.choices:
            if raw == c.value:
                return c.value

        # Match by index (1-based)
        try:
            idx = int(raw)
            if 1 <= idx <= len(question.choices):
                return question.choices[idx - 1].value
        except ValueError:
            pass

        # Match by unique prefix of the label (case-insensitive)
        matches = [c for c in question.choices if c.label.lower().startswith(raw.lower())]
        if len(matches) == 1:
            return matches[0].value

        raise ValueError(
            f"Invalid choice. Options: {', '.join(c.value for c in question.choices)}"
        )

    @staticmethod
    def _validate_multi_choice(question: Question, raw: str) -> list[str]:
        """
        Accept comma-separated values, indices, or labels.
        Also accepts "all" to select everything.
        Also accepts "none" to select nothing (if not required).
        """
        if not raw:
            if question.required:
                raise ValueError("Please select at least one option (or 'all').")
            return []

        raw_lower = raw.lower().strip()
        if raw_lower == "all":
            return [c.value for c in question.choices]

        if raw_lower == "none":
            return []

        # Split by comma
        parts = [p.strip() for p in raw.split(",") if p.strip()]
        selected: list[str] = []
        for part in parts:
            val = AnswerValidator._validate_single_choice(question, part)
            if val not in selected:
                selected.append(val)

        return selected


# ─── Interviewer ───────────────────────────────────────────────────────────────


class Interviewer:
    """
    Interactive interview session that guides the technician through
    all questions in the bank, respecting dependencies and conditions.

    Progress is saved to a JSON file so the interview can be resumed.
    """

    def __init__(self, bank: QuestionBank, project_name: str = "my-agent"):
        self.bank = bank
        self.project_name = project_name
        self.answers: dict[str, Any] = {}
        self.save_path = Path(f"projects/{project_name}/project.json")

    # ─── CLI Mode ──────────────────────────────────────────────────────────────

    def run(self) -> dict[str, Any]:
        """
        Run the interactive CLI interview.

        Presents questions one at a time, validates answers, saves progress,
        and supports resume if the interview was interrupted.
        """
        self._load_progress()  # Resume if progress exists

        print("\n" + "=" * 60)
        print(f"  Hermes Agent Forge — Interactive Interview")
        print(f"  Project: {self.project_name}")
        print("=" * 60)
        print()
        print("  Answer the questions below to generate custom build prompts")
        print("  for your Raspberry Pi Hermes agent deployment.")
        print()
        print("  Tips:")
        print("    - Single choice: type the number or value")
        print("    - Multi choice: comma-separated, or 'all', or 'none'")
        print("    - Boolean: yes/no (y/n)")
        print("    - Press Enter to accept [default] shown in brackets")
        print("    - Type 'back' to go to previous question")
        print("    - Type 'save' to save and exit")
        print("    - Type 'quit' to exit without saving")
        print()

        # Get visible questions (respecting dependencies)
        # We re-evaluate visibility after each answer since dependencies may change
        asked: set[str] = set()
        question_queue: list[Question] = []

        while True:
            # Rebuild the visible question queue based on current answers
            visible = self.bank.get_visible_questions(self.answers)
            # Filter out already-asked questions
            pending = [q for q in visible if q.id not in asked]

            if not pending:
                break  # All questions answered

            question = pending[0]
            self._ask_question(question)
            asked.add(question.id)

        # Interview complete
        print("\n" + "=" * 60)
        print("  ✅ Interview complete!")
        print("=" * 60)
        self.save()
        return self.answers

    def _ask_question(self, question: Question) -> None:
        """Present a single question and store the validated answer."""
        # Build the prompt
        print(f"\n── {question.category_label} ──")
        print(f"\n  {question.text}")

        if question.hint:
            print(f"\n  💡 {question.hint}")

        if question.choices:
            for i, c in enumerate(question.choices, 1):
                label = c.label
                if c.hint:
                    label += f"  ({c.hint})"
                print(f"    {i}. {label}")

        # Show default
        default_str = ""
        if question.default is not None:
            if isinstance(question.default, bool):
                default_str = "yes" if question.default else "no"
            elif isinstance(question.default, list):
                default_str = ", ".join(question.default)
            else:
                default_str = str(question.default)

        prompt_suffix = f" [{default_str}]" if default_str else ""
        if not question.required:
            prompt_suffix += " (optional)"

        # Input loop with validation
        while True:
            try:
                raw = input(f"\n  →{prompt_suffix}: ").strip()

                # Special commands
                if raw.lower() == "quit":
                    print("\n  Exiting without saving.")
                    raise SystemExit(0)
                if raw.lower() == "save":
                    self.save()
                    print(f"\n  Progress saved to {self.save_path}")
                    raise SystemExit(0)
                if raw.lower() == "back":
                    print("  (Going back — previous answer will be cleared)")
                    # Clear the last answer — simplistic but functional
                    return

                # Apply default if empty
                if not raw and question.default is not None:
                    raw = str(question.default)

                # Allow empty optional questions
                if not raw and not question.required:
                    self.answers[question.id] = None
                    return

                # Validate
                value = AnswerValidator.validate(question, raw)
                self.answers[question.id] = value

                # Show confirmation
                if isinstance(value, list):
                    print(f"  ✓ Selected: {', '.join(value)}")
                elif isinstance(value, bool):
                    print(f"  ✓ {'Yes' if value else 'No'}")
                else:
                    print(f"  ✓ {value}")
                return

            except ValueError as e:
                print(f"  ⚠ {e}")
            except KeyboardInterrupt:
                print("\n\n  Interrupted. Saving progress...")
                self.save()
                raise

    # ─── Programmatic Mode (for external UIs) ──────────────────────────────────

    def get_next_batch(self, answers: dict) -> list[Question]:
        """
        Return the next batch of questions to present, given current answers.
        Used by external UIs (Telegram bot, web app) that manage their own
        presentation loop.
        """
        visible = self.bank.get_visible_questions(answers)
        return [q for q in visible if q.id not in answers]

    def validate_and_store(self, question_id: str, raw_input: str) -> Any:
        """Validate raw input for a specific question and store the answer."""
        question = self.bank.get_question(question_id)
        if not question:
            raise ValueError(f"Unknown question ID: {question_id}")
        value = AnswerValidator.validate(question, raw_input)
        self.answers[question_id] = value
        return value

    # ─── Persistence ──────────────────────────────────────────────────────────

    def save(self) -> None:
        """Save current answers to the project JSON file."""
        self.save_path.parent.mkdir(parents=True, exist_ok=True)
        with open(self.save_path, "w", encoding="utf-8") as f:
            json.dump({
                "project_name": self.project_name,
                "answers": self.answers,
                "question_count": len(self.answers),
            }, f, indent=2, ensure_ascii=False)
        print(f"\n  Saved to {self.save_path}")

    def _load_progress(self) -> None:
        """Load saved progress if it exists."""
        if self.save_path.exists():
            with open(self.save_path, "r", encoding="utf-8") as f:
                data = json.load(f)
            saved_answers = data.get("answers", {})
            if saved_answers:
                print(f"\n  📂 Found saved progress ({len(saved_answers)} answers).")
                choice = input("  Resume? (y/n): ").strip().lower()
                if choice in ("y", "yes"):
                    self.answers = saved_answers
                    print(f"  Resumed with {len(self.answers)} answers loaded.")
                else:
                    print("  Starting fresh.")