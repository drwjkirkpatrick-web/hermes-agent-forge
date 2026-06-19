#!/usr/bin/env python3
"""
Hermes Agent Forge — CLI entry point.

An interactive framework that helps technicians design and generate
custom Hermes agent build prompts for Raspberry Pi deployments.

Usage:
    # Start or resume an interview
    python -m src.forge interview --project my-agent

    # Generate prompts from saved answers
    python -m src.forge generate --project my-agent --output ./my-agent-output

    # List all question categories
    python -m src.forge questions

    # Show a specific question's details
    python -m src.forge questions --id sms_provider_primary

    # Quick generate from a JSON answers file (non-interactive)
    python -m src.forge generate --answers ./answers.json --output ./output

The forge works in two phases:
1. Interview: Answer questions about the deployment
2. Generate: Produce customized build prompts for a coding agent

The output prompts are designed to be fed to Hermes Agent, Claude Code,
OpenAI Codex, or any coding agent that can generate code from natural language.
"""

import argparse
import json
import sys
from pathlib import Path

from .question_bank import QuestionBank
from .interviewer import Interviewer
from .generator import PromptGenerator


# ─── Commands ──────────────────────────────────────────────────────────────────


def cmd_interview(args: argparse.Namespace) -> None:
    """Start or resume an interactive interview session."""
    bank = QuestionBank(args.questions_dir)
    interviewer = Interviewer(bank, project_name=args.project)
    answers = interviewer.run()

    print(f"\n📊 Summary: {len(answers)} questions answered")
    print(f"💾 Saved to: projects/{args.project}/project.json")
    print(f"\nNext step: Generate prompts with:")
    print(f"  python -m src.forge generate --project {args.project}")


def cmd_generate(args: argparse.Namespace) -> None:
    """Generate prompts from saved interview answers."""
    if args.answers:
        # Direct generation from a JSON file
        answers_path = Path(args.answers)
    else:
        # From a saved project
        answers_path = Path(f"projects/{args.project}/project.json")

    if not answers_path.exists():
        print(f"❌ Error: {answers_path} not found.")
        print("   Run an interview first: python -m src.forge interview --project <name>")
        sys.exit(1)

    output_dir = args.output or f"output/{args.project}"
    generator = PromptGenerator(
        answers_path=str(answers_path),
        templates_dir=args.templates_dir,
        output_dir=output_dir,
    )
    generator.generate()
    print(f"\n🎉 Done! Your prompts are ready in: {output_dir}/")
    print(f"   Feed them to your coding agent (Hermes, Claude Code, Codex) in order.")
    print(f"   See BUILD_ORDER.md for the recommended sequence.")


def cmd_questions(args: argparse.Namespace) -> None:
    """List question categories or show a specific question."""
    bank = QuestionBank(args.questions_dir)

    if args.id:
        # Show specific question
        q = bank.get_question(args.id)
        if not q:
            print(f"Question '{args.id}' not found.")
            sys.exit(1)
        print(f"\n  ID: {q.id}")
        print(f"  Category: {q.category_label}")
        print(f"  Text: {q.text}")
        print(f"  Type: {q.type}")
        print(f"  Required: {q.required}")
        if q.hint:
            print(f"  Hint: {q.hint}")
        if q.choices:
            print(f"  Choices:")
            for i, c in enumerate(q.choices, 1):
                label = c.label
                if c.hint:
                    label += f" — {c.hint}"
                print(f"    {i}. {c.value}: {label}")
        if q.depends_on:
            print(f"  Depends on: {q.depends_on}")
        if q.feeds_into:
            print(f"  Feeds into: {', '.join(q.feeds_into)}")
        return

    # List all categories
    print("\n📚 Question Bank Categories:\n")
    total = 0
    for category in bank.categories:
        print(f"  {category.label}")
        print(f"    {category.description}")
        print(f"    Questions: {len(category.questions)}")
        if category.show_if:
            print(f"    Show if: {category.show_if}")
        for q in category.questions:
            req = "*" if q.required else " "
            print(f"      {req} {q.id}: {q.text[:60]}...")
        total += len(category.questions)
        print()

    print(f"Total: {total} questions across {len(bank.categories)} categories")


def cmd_list_templates(args: argparse.Namespace) -> None:
    """List available prompt templates."""
    templates_dir = Path(args.templates_dir)
    templates = sorted(templates_dir.glob("*.j2"))
    print("\n📄 Available Templates:\n")
    for t in templates:
        print(f"  {t.name}")
    print(f"\nTotal: {len(templates)} templates")


# ─── Main ─────────────────────────────────────────────────────────────────────


def main() -> None:
    parser = argparse.ArgumentParser(
        prog="forge",
        description="Hermes Agent Forge — Generate custom Hermes agent build prompts for Raspberry Pi",
    )
    parser.add_argument(
        "--questions-dir", default="questions",
        help="Directory containing question YAML files (default: questions/)",
    )
    parser.add_argument(
        "--templates-dir", default="templates",
        help="Directory containing Jinja2 templates (default: templates/)",
    )
    subparsers = parser.add_subparsers(dest="command", help="Available commands")

    # interview command
    interview_parser = subparsers.add_parser("interview", help="Start interactive interview")
    interview_parser.add_argument("--project", required=True, help="Project name")
    interview_parser.set_defaults(func=cmd_interview)

    # generate command
    gen_parser = subparsers.add_parser("generate", help="Generate prompts from answers")
    gen_parser.add_argument("--project", default=None, help="Project name (if using saved answers)")
    gen_parser.add_argument("--answers", default=None, help="Direct path to answers JSON file")
    gen_parser.add_argument("--output", default=None, help="Output directory (default: output/<project>)")
    gen_parser.set_defaults(func=cmd_generate)

    # questions command
    q_parser = subparsers.add_parser("questions", help="List question categories")
    q_parser.add_argument("--id", default=None, help="Show details for a specific question ID")
    q_parser.set_defaults(func=cmd_questions)

    # templates command
    t_parser = subparsers.add_parser("templates", help="List available prompt templates")
    t_parser.set_defaults(func=cmd_list_templates)

    args = parser.parse_args()
    if not args.command:
        parser.print_help()
        sys.exit(0)

    args.func(args)


if __name__ == "__main__":
    main()