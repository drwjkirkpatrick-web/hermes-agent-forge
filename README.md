# Hermes Agent Forge

> Interactive framework for generating custom Hermes agent build prompts for Raspberry Pi deployments.

**Repository:** [github.com/drwjkirkpatrick-web/hermes-agent-forge](https://github.com/drwjkirkpatrick-web/hermes-agent-forge)

---

## What It Does

A technician answers a series of interactive questions about their target deployment — hardware, communication channels, SMS provider, payment integration, database, domain, compliance, connectivity, power, and more. The forge then generates a **complete set of customized build prompts** that can be fed to a coding agent (Hermes, Claude Code, Codex) to generate the actual project code.

```
Technician answers questions → Forge generates prompts → Coding agent generates code → Raspberry Pi deployment
```

Think of it as: **the thing that builds the thing that builds the thing.**

---

## Why You Need This

Building a custom Hermes agent for a specific installation (clinic in Kenya, school in Oregon, retail shop in Nigeria) requires answering dozens of design questions before writing any code. This framework:

1. **Ensures nothing is missed** — 15 question categories covering every dimension
2. **Produces professional prompts** — battle-tested patterns from real deployments
3. **Customizes everything** — the prompts reference your specific answers
4. **Supports any coding agent** — output is plain-text prompts, ready to paste
5. **Saves hours** — no more writing prompts from scratch for each new install

---

## Quick Start

```bash
# Install dependencies
pip install -r requirements.txt

# Start an interactive interview (creates projects/my-agent/project.json)
python -m src.forge interview --project my-agent

# Generate prompts from saved answers
python -m src.forge generate --project my-agent --output ./my-agent-output

# List all question categories
python -m src.forge questions

# Generate from an existing answers file (non-interactive)
python -m src.forge generate --answers ./examples/kenya_clinic/project.json --output ./output/kenya-clinic
```

---

## How It Works

### 4 Layers

| Layer | What | Files |
|-------|------|-------|
| **Question Bank** | 15 YAML files with structured questions, choices, dependencies | `questions/*.yaml` |
| **Interactive Interview** | CLI wizard that guides the technician through all questions | `src/interviewer.py` |
| **Prompt Templates** | 15 Jinja2 templates that render into customized build prompts | `templates/*.prompt.j2` |
| **Generator Engine** | Combines answers + templates → outputs complete prompt set | `src/generator.py` |

### Question Categories

| # | Category | Key Questions |
|---|----------|-------------|
| 1 | Hardware | Pi model? RAM? Storage? USB modem? Solar? GPIO? |
| 2 | Communication | SMS? Telegram? USSD? WhatsApp? Voice? Two-way? |
| 3 | SMS Provider | Africa's Talking? Twilio? USB modem? Fallback? Sender ID? |
| 4 | Payments | M-Pesa? Stripe? Manual? Reconciliation mode? Matching strategy? |
| 5 | Database | PostgreSQL? SQLite? Local? Cloud? Redis? Backups? |
| 6 | Domain | School? Clinic? Retail? Farm? NGO? Multi-tenant? |
| 7 | Locale | Languages? Timezone? Currency? |
| 8 | Compliance | Kenya DPA? GDPR? FERPA? HIPAA? Audit trail? Retention? |
| 9 | Connectivity | Always online? Intermittent? Fully offline? Backlog flush? |
| 10 | Power | Stable grid? Solar? UPS? Auto-recovery? |
| 11 | Anti-Duplicate | Full 12-layer? Standard 6? Basic 3? None? Key strategy? |
| 12 | Business Logic | Reminders? Campaigns? Loyalty? Credit? Appointments? Callback? |
| 13 | Keywords | STATUS? PAID? CALL? BOOK? EXTENSION? Localized variants? |
| 14 | Templates | Tone? Variables? Opt-out? Segment limits? |
| 15 | Deployment | Docker Compose? Bare metal? CI/CD? Monitoring? Runbook? |

---

## Output Structure

After generation, you get:

```
my-agent-output/
├── README.md               # How to use the generated prompts
├── BUILD_ORDER.md           # Recommended prompt execution sequence
├── project.json             # Your interview answers (machine-readable)
├── prompts/
│   ├── 01_architecture.prompt
│   ├── 02_data_model.prompt
│   ├── 03_reminder_engine.prompt
│   ├── 04_sms_templates.prompt
│   ├── 05_inbound_workflow.prompt
│   ├── 06_payment_reconciliation.prompt   (if payments needed)
│   ├── 07_callback_hardship.prompt        (if callback/hardship needed)
│   ├── 08_scheduler_orchestration.prompt
│   ├── 09_security_compliance.prompt
│   ├── 10_mvp_scaffold.prompt
│   ├── 11_mpesa_integration.prompt        (if M-Pesa selected)
│   ├── 12_offline_resilience.prompt        (if offline/solar)
│   ├── 13_campaign_engine.prompt           (if campaigns/segmentation)
│   ├── 14_usb_modem.prompt                (if USB modem)
│   └── 15_deployment_runbook.prompt
├── scaffold/
│   ├── .env.example         # Pre-filled with your chosen providers
│   ├── docker-compose.yml   # With your selected services
│   └── prd/
│       └── PRODUCT_REQUIREMENTS.md  # Auto-generated from your answers
└── project.json
```

---

## How to Use the Generated Prompts

1. **Read `BUILD_ORDER.md`** — it lists the recommended sequence
2. **Feed each `.prompt` file to your coding agent** (Hermes, Claude Code, Codex) one at a time
3. **Copy `scaffold/.env.example`** to your project and fill in API keys
4. **Copy `scaffold/docker-compose.yml`** as your starting Docker config
5. **Review `scaffold/prd/PRODUCT_REQUIREMENTS.md`** for the full specification

### Example: Using with Hermes Agent

```bash
# Feed each prompt to Hermes in order
hermes chat -q "$(cat my-agent-output/prompts/01_architecture.prompt)"
hermes chat -q "$(cat my-agent-output/prompts/02_data_model.prompt)"
# ... continue through BUILD_ORDER.md
```

### Example: Using with Claude Code

```bash
# Paste prompt contents into Claude Code
cat my-agent-output/prompts/01_architecture.prompt | claude
```

---

## Example Scenarios

The `examples/` directory contains pre-filled answer sets for two scenarios:

### Kenya Clinic Agent
- **Hardware:** Raspberry Pi 4 (8GB), NVMe SSD, solar power
- **SMS:** Africa's Talking (primary) + Twilio (fallback)
- **Payments:** M-Pesa STK Push + C2B
- **Database:** PostgreSQL (local)
- **Domain:** Clinic — appointment reminders, M-Pesa payments
- **Languages:** English + Swahili (bilingual)
- **Compliance:** Kenya DPA (2019)
- **Connectivity:** Intermittent (rural 3G)

```bash
python -m src.forge generate --answers ./examples/kenya_clinic/project.json --output ./output/kenya-clinic
```

### Oregon School Agent
- **Hardware:** Raspberry Pi 5, NVMe SSD
- **SMS:** Twilio
- **Payments:** Stripe
- **Database:** PostgreSQL (local)
- **Domain:** K-12 School — tuition reminders
- **Languages:** English
- **Compliance:** FERPA
- **Connectivity:** Always online

```bash
python -m src.forge generate --answers ./examples/oregon_school/project.json --output ./output/oregon-school
```

---

## Project Structure

```
hermes-agent-forge/
├── src/
│   ├── __init__.py          # Package init
│   ├── forge.py             # CLI entry point (argparse commands)
│   ├── question_bank.py     # YAML question loader + dependency resolver
│   ├── interviewer.py        # Interactive CLI interview with validation
│   └── generator.py          # Jinja2 rendering engine + context builder
├── questions/                # 15 YAML question bank files
│   ├── 01_hardware.yaml
│   ├── 02_communication.yaml
│   ├── ... (15 files total)
│   └── 15_deployment.yaml
├── templates/                # Jinja2 prompt + supporting templates
│   ├── 01_architecture.prompt.j2
│   ├── ... (15 prompt templates)
│   ├── 15_deployment_runbook.prompt.j2
│   ├── output_README.md.j2
│   ├── BUILD_ORDER.md.j2
│   ├── env_example.j2
│   ├── docker_compose.yml.j2
│   └── prd.md.j2
├── examples/
│   ├── kenya_clinic/
│   │   └── project.json     # Pre-filled answers for Kenya clinic scenario
│   └── oregon_school/
│       └── project.json     # Pre-filled answers for Oregon school scenario
├── docs/
│   └── architecture.md       # Framework architecture overview
├── requirements.txt
├── .gitignore
└── README.md                 # This file
```

---

## Proven Patterns

The prompt templates are based on real, production-deployed systems:

- **SMS-Tuition-Agent** — School tuition reminder system (Twilio, FERPA, ARM64)
- **SMS-First-Agent** — Kenyan small business SMS platform (Africa's Talking, M-Pesa, Kenya DPA)

Both systems use the **12-layer anti-duplicate algorithm** — deterministic message keys, DB-level `ON CONFLICT DO NOTHING`, `FOR UPDATE SKIP LOCKED`, provider-side idempotency, webhook dedup, state machine, and business-logic suppression. Running the scheduler 100 times produces zero duplicates.

---

## Extending the Forge

### Adding a New Question

1. Edit the appropriate YAML file in `questions/`
2. Add a new question with `id`, `text`, `type`, `choices`, and `feeds_into`
3. The interviewer will automatically pick it up

### Adding a New Prompt Template

1. Create a new `.prompt.j2` file in `templates/`
2. Reference answer variables using `{{variable}}` syntax
3. Use `{% if needs_feature %}...{% endif %}` for conditional sections
4. Add the template ID to `prompt_ids` in `src/generator.py` (ContextBuilder)

### Adding a New Question Category

1. Create a new YAML file in `questions/` (numbered sequentially)
2. The loader will pick it up automatically

---

## License

MIT — see [LICENSE](LICENSE)