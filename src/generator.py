"""
Prompt Generator — Combines interview answers with Jinja2 templates
to produce a complete set of customized build prompts.

This is the "forge" itself: it takes the technician's answers and produces
the prompt files that a coding agent (Hermes, Claude Code, Codex) will
consume to generate the actual project code.

The generator:
1. Loads the interview answers (project.json)
2. Loads all Jinja2 templates from the templates/ directory
3. Filters templates based on the answers (skip templates for unused features)
4. Renders each template with the answers as context
5. Writes the rendered prompts to the output directory
6. Generates supporting files (README, BUILD_ORDER, .env.example, etc.)

Output structure:
    output_dir/
    ├── README.md               # How to use the generated prompts
    ├── BUILD_ORDER.md           # Recommended prompt execution order
    ├── project.json             # Copy of the interview answers
    ├── prompts/
    │   ├── 01_architecture.prompt
    │   ├── 02_data_model.prompt
    │   ├── ... (10-15 customized prompts)
    ├── scaffold/
    │   ├── .env.example
    │   ├── docker-compose.yml
    │   └── deploy/
    │       └── arm64-setup.md
    └── prd/
        └── PRODUCT_REQUIREMENTS.md
"""

import json
import shutil
from pathlib import Path
from typing import Any

from jinja2 import Environment, FileSystemLoader, select_autoescape

from .question_bank import QuestionBank


# ─── Context Builder ───────────────────────────────────────────────────────────


class ContextBuilder:
    """
    Transforms raw interview answers into a rich Jinja2 context dict.

    The raw answers are just {question_id: value}. This class adds:
    - Derived values (e.g., needs_postgresql = True if database_engine == 'postgresql')
    - Human-readable labels for choices (e.g., "Africa's Talking" instead of "africas_talking")
    - Feature flags (e.g., needs_sms, needs_payments, needs_campaigns)
    - Template variables for common patterns
    """

    def __init__(self, answers: dict[str, Any], bank: QuestionBank):
        self.answers = answers
        self.bank = bank

    def build(self) -> dict[str, Any]:
        """Build the full Jinja2 context from raw answers."""
        ctx: dict[str, Any] = dict(self.answers)  # Start with raw answers

        # ─── Feature Flags ────────────────────────────────────────────────────

        ctx["needs_sms"] = "sms" in (ctx.get("comm_channels") or [])
        ctx["needs_telegram"] = "telegram" in (ctx.get("comm_channels") or [])
        ctx["needs_ussd"] = "ussd" in (ctx.get("comm_channels") or [])
        ctx["needs_whatsapp"] = "whatsapp" in (ctx.get("comm_channels") or [])
        ctx["needs_voice"] = "voice" in (ctx.get("comm_channels") or [])
        ctx["needs_email"] = "email" in (ctx.get("comm_channels") or [])
        ctx["needs_api"] = "api" in (ctx.get("comm_channels") or [])

        ctx["needs_payments"] = ctx.get("needs_payments", False)
        ctx["needs_mpesa"] = any(
            p in (ctx.get("payment_providers") or [])
            for p in ("mpesa_stk", "mpesa_c2b")
        )
        ctx["needs_stripe"] = "stripe" in (ctx.get("payment_providers") or [])
        ctx["needs_flutterwave"] = "flutterwave" in (ctx.get("payment_providers") or [])

        ctx["needs_campaigns"] = ctx.get("features_campaigns", False)
        ctx["needs_loyalty"] = ctx.get("features_loyalty", False)
        ctx["needs_credit"] = ctx.get("features_credit", False)
        ctx["needs_segmentation"] = ctx.get("features_segmentation", False)
        ctx["needs_appointments"] = ctx.get("features_appointments", False)
        ctx["needs_callback"] = ctx.get("features_callback", True)
        ctx["needs_hardship"] = ctx.get("features_hardship", False)
        ctx["needs_business_hours"] = ctx.get("features_business_hours", True)
        ctx["needs_quiet_hours"] = ctx.get("features_quiet_hours", True)

        ctx["needs_redis"] = ctx.get("needs_redis", True)
        ctx["needs_audit_trail"] = ctx.get("needs_audit_trail", True)
        ctx["needs_pii_masking"] = ctx.get("needs_pii_masking", True)
        ctx["needs_cost_tracking"] = ctx.get("sms_cost_tracking", True)
        ctx["needs_usb_modem"] = ctx.get("has_usb_modem", False)
        ctx["needs_gpio"] = ctx.get("has_gpio_sensors", False)
        ctx["needs_solar_power"] = ctx.get("has_solar_power", False)

        # Anti-duplicate
        ctx["anti_dup_full"] = ctx.get("anti_dup_level") == "full_12_layer"
        ctx["anti_dup_standard"] = ctx.get("anti_dup_level") == "standard_6_layer"
        ctx["anti_dup_basic"] = ctx.get("anti_dup_level") == "basic_3_layer"
        ctx["anti_dup_none"] = ctx.get("anti_dup_level") == "none"

        # ─── Database ──────────────────────────────────────────────────────────

        ctx["db_is_postgresql"] = ctx.get("database_engine") == "postgresql"
        ctx["db_is_sqlite"] = ctx.get("database_engine") == "sqlite"
        ctx["db_is_mysql"] = ctx.get("database_engine") == "mysql"
        ctx["db_is_managed"] = ctx.get("database_engine") in ("supabase", "planetscale")
        ctx["db_is_local"] = ctx.get("database_location") == "local"

        # ─── Connectivity ─────────────────────────────────────────────────────

        conn = ctx.get("connectivity_profile", "always_online")
        ctx["conn_offline_capable"] = conn in ("intermittent", "mostly_offline", "fully_offline")
        ctx["conn_needs_watcher"] = conn in ("mostly_online", "intermittent", "mostly_offline")

        # ─── Deployment ───────────────────────────────────────────────────────

        ctx["deploy_docker"] = ctx.get("deployment_method") == "docker_compose"
        ctx["deploy_bare"] = ctx.get("deployment_method") == "bare_metal"
        ctx["deploy_k3s"] = ctx.get("deployment_method") == "k3s"

        # ─── Human-readable labels for key choices ─────────────────────────────

        ctx["sms_provider_label"] = self._label_for("sms_provider_primary")
        ctx["db_engine_label"] = self._label_for("database_engine")
        ctx["domain_type_label"] = self._label_for("domain_type")
        ctx["compliance_label"] = ", ".join(
            self._label_for_choice("compliance_framework", v)
            for v in (ctx.get("compliance_framework") or [])
        ) or "Basic"
        ctx["power_label"] = self._label_for("power_profile")
        ctx["connectivity_label"] = self._label_for("connectivity_profile")

        # ─── Language labels ──────────────────────────────────────────────────

        lang_map = {
            "en": "English", "sw": "Swahili", "fr": "French", "am": "Amharic",
            "ha": "Hausa", "yo": "Yoruba", "ig": "Igbo", "ar": "Arabic",
            "pt": "Portuguese", "es": "Spanish",
        }
        langs = ctx.get("languages") or ["en"]
        ctx["languages_labels"] = [lang_map.get(l, l) for l in langs]
        ctx["is_bilingual"] = len(langs) > 1

        # ─── Docker service list ──────────────────────────────────────────────

        services = ["app", "worker"]
        if ctx.get("needs_redis"):
            services.append("redis")
        if ctx.get("db_is_postgresql") and ctx.get("db_is_local"):
            services.append("db")
        elif ctx.get("db_is_mysql") and ctx.get("db_is_local"):
            services.append("db")
        ctx["docker_services"] = services

        # ─── Prompt selection ─────────────────────────────────────────────────
        # Determine which prompt templates should be generated

        prompt_ids = [
            "01_architecture", "02_data_model", "03_reminder_engine",
            "04_sms_templates", "05_inbound_workflow", "08_scheduler_orchestration",
            "09_security_compliance", "10_mvp_scaffold",
        ]

        if ctx["needs_payments"]:
            prompt_ids.append("06_payment_reconciliation")
        if ctx["needs_callback"] or ctx["needs_hardship"]:
            prompt_ids.append("07_callback_hardship")
        if ctx["needs_mpesa"]:
            prompt_ids.append("11_mpesa_integration")
        if ctx["conn_offline_capable"] or ctx["needs_solar_power"]:
            prompt_ids.append("12_offline_resilience")
        if ctx["needs_campaigns"] or ctx["needs_segmentation"]:
            prompt_ids.append("13_campaign_engine")
        if ctx["needs_usb_modem"]:
            prompt_ids.append("14_usb_modem")
        prompt_ids.append("15_deployment_runbook")

        # Sort to ensure numbering
        ctx["prompt_ids"] = sorted(prompt_ids)

        return ctx

    def _label_for(self, question_id: str) -> str:
        """Get the human-readable label for a single-choice answer."""
        value = self.answers.get(question_id)
        return self._label_for_choice(question_id, value)

    def _label_for_choice(self, question_id: str, value: str) -> str:
        """Get the label for a specific choice value of a question."""
        question = self.bank.get_question(question_id)
        if not question:
            return str(value)
        for c in question.choices:
            if c.value == value:
                return c.label
        return str(value)


# ─── Generator ─────────────────────────────────────────────────────────────────


class PromptGenerator:
    """
    The forge engine: generates a complete set of customized build prompts
    from interview answers and Jinja2 templates.

    Usage:
        generator = PromptGenerator(
            answers_path="projects/my-agent/project.json",
            templates_dir="templates/",
            output_dir="output/my-agent/",
        )
        generator.generate()
    """

    def __init__(
        self,
        answers_path: str,
        templates_dir: str = "templates",
        output_dir: str = "output",
    ):
        self.answers_path = Path(answers_path)
        self.templates_dir = Path(templates_dir)
        self.output_dir = Path(output_dir)

        # Load answers
        with open(self.answers_path, "r", encoding="utf-8") as f:
            data = json.load(f)
        self.answers = data.get("answers", {})
        self.project_name = data.get("project_name", "my-agent")

        # Load question bank (for label lookups)
        bank_dir = self.answers_path.parent.parent.parent / "questions"
        if not bank_dir.exists():
            bank_dir = Path("questions")
        self.bank = QuestionBank(str(bank_dir))

        # Build Jinja2 environment
        self.env = Environment(
            loader=FileSystemLoader(str(self.templates_dir)),
            autoescape=select_autoescape(["html", "xml"]),
            trim_blocks=True,
            lstrip_blocks=True,
            keep_trailing_newline=True,
        )

        # Build context
        self.context = ContextBuilder(self.answers, self.bank).build()

    def generate(self) -> str:
        """
        Generate all prompt files and supporting files.
        Returns the output directory path.
        """
        print(f"\n🔨 Forging prompts for project: {self.project_name}")
        print(f"   Output: {self.output_dir}")

        # Create output directory structure
        self._create_dirs()

        # Generate prompt files
        prompt_ids: list[str] = self.context["prompt_ids"]
        generated_prompts: list[str] = []

        for prompt_id in prompt_ids:
            template_name = f"{prompt_id}.prompt.j2"
            template_path = self.templates_dir / template_name
            if template_path.exists():
                output = self._render_template(template_name)
                output_file = self.output_dir / "prompts" / f"{prompt_id}.prompt"
                output_file.write_text(output, encoding="utf-8")
                generated_prompts.append(prompt_id)
                print(f"   ✓ {prompt_id}.prompt")
            else:
                print(f"   ⚠ {prompt_id}: template not found ({template_name})")

        # Generate supporting files
        self._generate_readme(generated_prompts)
        self._generate_build_order(generated_prompts)
        self._generate_env_example()
        self._generate_docker_compose()
        self._generate_prd()
        self._copy_project_json()

        print(f"\n✅ Generated {len(generated_prompts)} prompts + supporting files")
        print(f"   Output: {self.output_dir}/")

        return str(self.output_dir)

    def _create_dirs(self) -> None:
        """Create the output directory structure."""
        for subdir in ["prompts", "scaffold/deploy", "scaffold/prd"]:
            (self.output_dir / subdir).mkdir(parents=True, exist_ok=True)

    def _render_template(self, template_name: str) -> str:
        """Render a Jinja2 template with the context."""
        template = self.env.get_template(template_name)
        return template.render(**self.context)

    def _generate_readme(self, prompt_ids: list[str]) -> None:
        """Generate the output README.md."""
        readme_template = self.env.get_template("output_README.md.j2")
        # Merge prompt_ids into context (overwrite if already present)
        ctx = {**self.context, "project_name": self.project_name, "prompt_ids": prompt_ids}
        output = readme_template.render(**ctx)
        (self.output_dir / "README.md").write_text(output, encoding="utf-8")
        print("   ✓ README.md")

    def _generate_build_order(self, prompt_ids: list[str]) -> None:
        """Generate BUILD_ORDER.md showing the recommended execution sequence."""
        order_template = self.env.get_template("BUILD_ORDER.md.j2")
        ctx = {**self.context, "project_name": self.project_name, "prompt_ids": prompt_ids}
        output = order_template.render(**ctx)
        (self.output_dir / "BUILD_ORDER.md").write_text(output, encoding="utf-8")
        print("   ✓ BUILD_ORDER.md")

    def _generate_env_example(self) -> None:
        """Generate a customized .env.example based on chosen providers."""
        env_template = self.env.get_template("env_example.j2")
        output = env_template.render(**self.context)
        (self.output_dir / "scaffold" / ".env.example").write_text(output, encoding="utf-8")
        print("   ✓ scaffold/.env.example")

    def _generate_docker_compose(self) -> None:
        """Generate a customized docker-compose.yml."""
        if not self.context.get("deploy_docker"):
            return
        compose_template = self.env.get_template("docker_compose.yml.j2")
        output = compose_template.render(**self.context)
        (self.output_dir / "scaffold" / "docker-compose.yml").write_text(output, encoding="utf-8")
        print("   ✓ scaffold/docker-compose.yml")

    def _generate_prd(self) -> None:
        """Generate a Product Requirements Document from the answers."""
        prd_template = self.env.get_template("prd.md.j2")
        output = prd_template.render(project_name=self.project_name, **self.context)
        (self.output_dir / "scaffold" / "prd" / "PRODUCT_REQUIREMENTS.md").write_text(
            output, encoding="utf-8"
        )
        print("   ✓ scaffold/prd/PRODUCT_REQUIREMENTS.md")

    def _copy_project_json(self) -> None:
        """Copy the project.json (interview answers) to the output."""
        shutil.copy2(self.answers_path, self.output_dir / "project.json")
        print("   ✓ project.json")