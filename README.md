# Mailer

Automate **Gmail** job applications and **LinkedIn** outreach from one entry point.

All commands run through `main.py`. Logs live under `logs/email/`, `logs/linkedin/`, and `logs/companies/<Company>/`.

---

## Setup

```bash
cd /path/to/Mailer
pip3 install -r requirements.txt
playwright install chromium   # LinkedIn only
```

| What | Where |
|------|--------|
| Secrets (Gmail, LinkedIn, OpenAI, search URL) | `variables.env` |
| Defaults (pacing, caps, keywords) | `config/settings.py` |
| Email recipients | `data/job_applications.csv` |

LinkedIn automation needs **Python 3.11+** (Playwright). The runtime auto-retries with `python3.11` if your default `python3` lacks deps.

---

## Help

```bash
python3 main.py                      # overview
python3 main.py --help
python3 main.py linkedin             # subcommands + examples
python3 main.py linkedin reengage --help
python3 main.py email --help
```

`help` works like `--help` (e.g. `python3 main.py help linkedin reengage`).

---

## Command reference

### Email (Gmail)

| Goal | Command |
|------|---------|
| Preview templates | `python3 main.py email --preview --rows 3` |
| Send applications | `python3 main.py email` |

### LinkedIn (Playwright — recommended)

| Goal | Command |
|------|---------|
| Screenshot search → messages | `python3 main.py linkedin screenshot --company Microsoft --pages 3` |
| Same + send in browser | `python3 main.py linkedin screenshot --company Microsoft --pages 3 --send --max-sends 10` |
| Connect + ChatGPT note | `python3 main.py linkedin connect --company Stripe --position "Talent Recruiter" --use-vision --send` |
| DOM outreach (no screenshots) | `python3 main.py linkedin dom --company Microsoft --pages 3` |
| Legacy job-tone follow-ups | `python3 main.py linkedin dom --follow-up-only` |
| **Ghosted inbox re-engage** | `python3 main.py linkedin reengage --dry-run` then `--send` |

Subcommands: `screenshot`, `connect`, `dom`, `reengage` (plus aliases `msgs`, `outreach`).

**Re-engage vs DOM follow-up:** `linkedin reengage` scans the **messaging inbox** with curious, non-job tone. `linkedin dom --follow-up-only` uses `recruiter_outreach.csv` and job-seeking copy — different workflow.

### LinkedIn (Selenium legacy, via email CLI)

| Goal | Command |
|------|---------|
| Extract names | `python3 main.py email --extract-names` |
| Connection requests | `python3 main.py email --linkedin-connections` |
| Extract + connect | `python3 main.py email --linkedin-connections --extract-names` |
| Message 1st-degree | `python3 main.py email --linkedin-messages` |

Set `LINKEDIN_POSITION`, `LINKEDIN_COMPANY`, `LINKEDIN_PAGES` in `config/settings.py`.

### Tools

| Goal | Command |
|------|---------|
| Merge position CSVs | `python3 tools/merge_linkedin_names_to_jobs.py <Company> logs/companies/<Company>` |
| Debug login | `python3.11 scripts/linkedin/debug_linkedin_login.py` |
| Test search flow | `python3.11 scripts/linkedin/test_linkedin_search_flow.py --company Microsoft` |

---

## Project layout

```
Mailer/
├── main.py                 # Entry: email | linkedin <subcommand>
├── variables.env
├── requirements.txt
│
├── cli/
│   ├── email/send_email.py
│   └── linkedin/           # Optional direct runners (prefer main.py)
│
├── config/
│   ├── settings.py
│   ├── environment.py
│   └── templates/          # email/, linkedin.py, reengage.py, per-company/
│
├── linkedin/               # Playwright implementation
├── data/job_applications.csv
├── tools/
├── scripts/linkedin/       # Diagnostics
├── archive/
└── logs/
    ├── email/
    ├── linkedin/           # browser profile, reengage_log.csv
    └── companies/<Company>/
```

---

## Configuration

### `variables.env`

| Variable | Purpose |
|----------|---------|
| `SENDER_EMAIL`, `PASSWORD_EMAIL` | Gmail |
| `LINKEDIN_EMAIL`, `LINKEDIN_PASSWORD` | LinkedIn |
| `RESUME_LINK` | Template links |
| `LINKEDIN_OUTREACH_SEARCH_URL` | People search URL from browser |
| `OPENAI_API_KEY` (+ `_2`, …) | Vision / drafting |

Do not commit secrets.

### Notable settings (`config/settings.py`)

| Setting | Purpose |
|---------|---------|
| `SLOW_FACTOR` | Scale all delays |
| `OUTREACH_FOLLOWUP_DAYS` | Skip send if you messaged thread within N days (default 7) |
| `OUTREACH_LOG_RECONTACT_DAYS` | Skip if already in `linkedin_outreach_log.csv` (default 7) |
| `REENGAGE_MIN_DAYS` / `REENGAGE_COOLDOWN_DAYS` | Ghosted thread min age / re-send cooldown (7 / 30) |
| `REENGAGE_MAX_PER_SESSION` | Cap re-engage sends per run (default 100) |
| `LINKEDIN_OUTREACH_SKIP_NAMES` | Comma-separated names to skip |

Search URL priority: `variables.env` → `config/settings.py`.

### Template placeholders

- **Email:** `{first_name}`, `{company}`, `{role}`, `{resume_link}`, `{job_id}`, …
- **LinkedIn:** `{first_name}`, `{company}`, `{role}`, `{resume_link}`
- **Re-engage:** `{first_name}` only (no job pitch)

---

## Gmail

**CSV header:** `name,email,company,role,job_id`

```csv
Erika Williams,erika@company.com,OpenAI,Product Manager,1234
```

Quote fields that contain commas. Use `logs/email/sent.log` to avoid duplicate sends when `REPEAT_ALLOWED` is off.

Open **Google Chrome** once before the first run.

---

## LinkedIn screenshot outreach

1. Run a People search on LinkedIn.
2. Paste the URL into `variables.env` as `LINKEDIN_OUTREACH_SEARCH_URL`.
3. Generate, then optionally send:

```bash
python3 main.py linkedin screenshot --company Microsoft --pages 3
python3 main.py linkedin screenshot --company Microsoft --pages 3 --send --max-sends 10
```

| Output | Path |
|--------|------|
| Copy-paste messages | `logs/companies/<Co>/screenshot_msgs/messages_to_copy.md` |
| Send summary | `.../send_summary.md` |
| Outreach log | `.../linkedin_outreach_log.csv` |

Useful flags: `--use-vision`, `--url`, `--force-send`, `--force-resend`, `--no-profile-vision`, `--otp`.

---

## LinkedIn connect outreach

```bash
python3 main.py linkedin connect --company Stripe --position "Talent Recruiter" --pages 5 --use-vision --send --max-sends 20
```

Notes are capped at 250 characters. Requires `--company` and `--position`.

---

## LinkedIn ghosted re-engagement

For **1st-degree** inbox threads where you sent last, they never replied, and last activity is **≥ 7 days** ago.

- Curious questions by role (EM, senior/staff, principal, recruiter)
- Profile vision for personalization; humanized tone (no job/referral/follow-up language)
- Not the same as screenshot outreach or DOM follow-ups

```bash
python3 main.py linkedin reengage --dry-run --max-sends 50
python3 main.py linkedin reengage --send --max-sends 100
```

| Output | Path |
|--------|------|
| Send log (30d cooldown) | `logs/linkedin/reengage_log.csv` |
| Dry-run previews | `logs/linkedin/reengage_previews.md` |
| Screenshots | `logs/linkedin/reengage/` |

Success metric: **reply** (manual tracking in v1).

---

## LinkedIn DOM outreach

```bash
python3 main.py linkedin dom --company Microsoft --pages 3
python3 main.py linkedin dom --dry-run
python3 main.py linkedin dom --follow-up-only
```

Log: `logs/companies/<Company>/recruiter_outreach.csv`

---

## Switching companies

1. Update `LINKEDIN_OUTREACH_SEARCH_URL` in `variables.env`.
2. Pass `--company <Name>` (logs → `logs/companies/<Name>/`).

Per-company email templates: `config/templates/<company>/`.

---

## Troubleshooting

| Issue | Fix |
|-------|-----|
| `ModuleNotFoundError: playwright` | `pip install -r requirements.txt && playwright install chromium`, or use `python3.11` |
| Import errors | Run from repo root (`Mailer/`) |
| Already messaged someone | Screenshot send uses thread vision; tune `OUTREACH_FOLLOWUP_DAYS` |
| Connect sends 0/N | Check logs; profile modal / note length; try `--max-sends 1` |
| Re-engage skips everyone | Recent inbox activity (under 7d) or already in `reengage_log.csv` |

**Smoke check (no browser for email preview):**

```bash
python3 main.py email --preview --rows 1
python3 main.py linkedin screenshot --help
```

---

## Archive

Do not use `archive/scripts/obsolete_msft_test_flow.py` (broken legacy Microsoft flow).
