"""
Hermes Agent Forge — Interactive framework for generating custom Hermes agent
build prompts for Raspberry Pi deployments.

This package provides:
- Question bank loading from YAML files
- Interactive interview (CLI or Telegram)
- Jinja2-based prompt template engine
- Project scaffolding generator

Usage:
    python -m src.forge interview --project my-agent
    python -m src.forge generate --project my-agent --output ./my-agent-out
"""