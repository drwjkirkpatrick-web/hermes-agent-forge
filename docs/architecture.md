# Hermes Agent Forge — Architecture

## Overview

The forge is a 4-layer system that transforms technician interview answers into
customized build prompts for Hermes agent deployments on Raspberry Pi.

```
┌─────────────────────────────────────────────────────────┐
│                    Technician (Human)                     │
│                   Answers questions                       │
└────────────────────────┬────────────────────────────────┘
                         │
                         ▼
┌─────────────────────────────────────────────────────────┐
│              Layer 1: Question Bank                       │
│   15 YAML files with structured questions + dependencies  │
│   questions/*.yaml                                        │
└────────────────────────┬────────────────────────────────┘
                         │ answers (project.json)
                         ▼
┌─────────────────────────────────────────────────────────┐
│              Layer 2: Interactive Interview               │
│   CLI wizard with validation, resume, progress saving    │
│   src/interviewer.py                                     │
└────────────────────────┬────────────────────────────────┘
                         │ validated answers
                         ▼
┌─────────────────────────────────────────────────────────┐
│              Layer 3: Context Builder                    │
│   Transforms raw answers → feature flags + labels        │
│   src/generator.py (ContextBuilder class)                │
└────────────────────────┬────────────────────────────────┘
                         │ rich context dict
                         ▼
┌─────────────────────────────────────────────────────────┐
│              Layer 4: Prompt Generator (The Forge)       │
│   Jinja2 templates + context → customized prompts        │
│   src/generator.py (PromptGenerator class)               │
│   templates/*.prompt.j2                                  │
└────────────────────────┬────────────────────────────────┘
                         │ generated output
                         ▼
┌─────────────────────────────────────────────────────────┐
│              Output: Prompt Set + Scaffold               │
│   prompts/*.prompt    ← Feed to coding agent             │
│   scaffold/.env.example, docker-compose.yml, prd.md      │
│   BUILD_ORDER.md, README.md                              │
└─────────────────────────────────────────────────────────┘
```

## Design Principles

### 1. Technician-Driven
Every decision is made by the technician through the interview. No hidden defaults
that affect the output — all choices are explicit.

### 2. Conditional Output
The forge only generates prompts relevant to the deployment. If the technician says
"no payments," no payment reconciliation prompt is generated. If they say "no M-Pesa,"
no M-Pesa integration prompt appears. This is handled through:
- `show_if` at the category level (YAML)
- `depends_on` at the question level (YAML)
- `feeds_into` mapping (question → template)
- Feature flags in ContextBuilder (Python)
- `{% if needs_X %}` conditionals in Jinja2 templates

### 3. Proven Patterns
All prompt templates are based on real, production-deployed systems:
- SMS-Tuition-Agent (school tuition reminders, Twilio, FERPA, ARM64)
- SMS-First-Agent (Kenyan business SMS, Africa's Talking, M-Pesa, Kenya DPA)

### 4. Extensible
Adding a new question, template, or category requires:
- Questions: Edit/add a YAML file — loader picks it up automatically
- Templates: Create a .j2 file — add ID to ContextBuilder's prompt_ids list
- Categories: Create a new YAML file — auto-loaded

## File Responsibilities

| File | Responsibility |
|------|---------------|
| `src/forge.py` | CLI entry point, argparse commands |
| `src/question_bank.py` | YAML loading, dependency resolution, visibility checking |
| `src/interviewer.py` | Interactive CLI Q&A, answer validation, progress save/resume |
| `src/generator.py` | Context building (answers → feature flags), Jinja2 rendering, output writing |
| `questions/*.yaml` | Question definitions with choices, hints, dependencies |
| `templates/*.prompt.j2` | Jinja2 prompt templates that render into build prompts |
| `templates/*.j2` | Supporting templates (README, .env, docker-compose, PRD) |