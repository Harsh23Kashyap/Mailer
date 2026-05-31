# Mailer

Automated **Gmail** job applications and **LinkedIn** recruiter outreach. Folder and file names describe what they do; logs are split under `logs/email/`, `logs/linkedin/`, and `logs/companies/`.

---

## Quick start

```bash
cd /path/to/Mailer
pip3 install -r requirements.txt
```

| File | What to edit |
|------|----------------|
| `variables.env` | Gmail, LinkedIn, resume link, search URL, OpenAI keys |
| `config/settings.py` | Pacing, defaults, connection-search lists |
| `data/job_applications.csv` | Who to email (`data/jobs.csv` is a symlink to the same file) |

Preview (no browser):

```bash
python3 send_email.py --preview --rows 3
```

LinkedIn needs **Python 3.11+** and Playwright (`pip3 install playwright && playwright install chromium`).

---

## Commands

### Gmail

| Goal | Command |
|------|---------|
| Preview templates | `python3 send_email.py --preview --rows 3` |
| Send emails | `python3 send_email.py` |

### LinkedIn (recommended)

| Goal | Command |
|------|---------|
| Screenshot search → copy-paste messages | `python3.11 linkedin_screenshot_outreach.py --company Microsoft --pages 3` |
| Same + send in browser | `python3.11 linkedin_screenshot_outreach.py --company Microsoft --pages 3 --send --max-sends 10` |
| Send without 7-day thread check | add `--force-send` to the send command above |
| DOM outreach (no screenshots) | `python3.11 linkedin_dom_outreach.py --company Microsoft --pages 3` |
| Follow-ups only | `python3.11 linkedin_dom_outreach.py --follow-up-only` |
| **Connect + ChatGPT note** (screenshot, ≤250 chars) | `python3.11 linkedin_connect_outreach.py --company Microsoft --position "Talent Recruiter" --pages 2 --use-vision --send` |
| Connect notes only (no send) | `python3.11 linkedin_connect_outreach.py --company Microsoft --position "Technical Recruiter" --use-vision` |
| **Ghosted inbox re-engage** (curious questions, no job tone) | `python3.11 linkedin_reengage.py --dry-run --max-sends 100` then `python3.11 linkedin_reengage.py --send --max-sends 100` |

**Legacy wrappers** (same behavior): `linkedin_screenshot_msgs.py`, `linkedin_outreach.py`.

**Not the same as** `--follow-up-only` on `linkedin_dom_outreach.py` (that uses recruiter job-seeking follow-up copy from `recruiter_outreach.csv`, not the messaging inbox).

### LinkedIn via `send_email.py`

Configure `LINKEDIN_POSITION`, `LINKEDIN_COMPANY`, `LINKEDIN_PAGES` in `config/settings.py`.

| Goal | Command |
|------|---------|
| Extract names only | `python3 send_email.py --extract-names` |
| Connection requests | `python3 send_email.py --linkedin-connections` |
| Extract + connect | `python3 send_email.py --linkedin-connections --extract-names` |
| Message 1st-degree | `python3 send_email.py --linkedin-messages` |

### Tools & diagnostics

| Goal | Command |
|------|---------|
| Merge `position_*.csv` → company CSV | `python3 tools/merge_linkedin_names_to_jobs.py Mistral_AI logs/companies/Mistral_AI` |
| Debug LinkedIn login | `python3.11 scripts/linkedin/debug_linkedin_login.py` |
| Test search + first batch | `python3.11 scripts/linkedin/test_linkedin_search_flow.py --company Microsoft` |

Do **not** use `archive/scripts/obsolete_msft_test_flow.py` (archived).

---

## Project layout

```
Mailer/
├── send_email.py
├── linkedin_screenshot_outreach.py
├── linkedin_dom_outreach.py
├── linkedin_screenshot_msgs.py          # wrapper → screenshot_outreach
├── linkedin_connect_outreach.py         # wrapper → connect_outreach
├── linkedin_reengage.py                 # wrapper → reengage_outreach (inbox ghosted threads)
├── linkedin_outreach.py                 # wrapper → dom_outreach
├── variables.env
├── requirements.txt
│
├── config/
│   ├── settings.py                      # Behavior & template imports
│   ├── environment.py                   # Paths, env vars, delays
│   └── templates/
│       ├── default/, google/, stripe/, databricks/, adobe/
│       ├── linkedin.py                  # LinkedIn DM templates
│       ├── reengage.py                  # Ghosted-thread re-engage templates
│       └── signature.py
│
├── data/
│   ├── job_applications.csv
│   └── jobs.csv → job_applications.csv
│
├── linkedin/
│   ├── screenshot_outreach.py           # Screenshot pipeline + optional send
│   ├── dom_outreach.py                  # DOM card-by-card outreach
│   ├── send_message.py
│   ├── connect_outreach.py
│   ├── reengage_outreach.py             # Inbox ghosted re-engagement runner
│   ├── inbox_crawler.py
│   ├── reengage_eligibility.py
│   ├── openai_reengage.py
│   ├── message_composer.py
│   ├── thread_history_check.py          # Scroll thread + vision skip
│   ├── browser_session.py
│   ├── openai_vision.py
│   ├── openai_helpers.py
│   ├── context.py
│   └── filters.py
│
├── tools/
│   └── merge_linkedin_names_to_jobs.py
│
├── scripts/
│   └── linkedin/
│       ├── debug_linkedin_login.py
│       ├── test_linkedin_search_flow.py
│       └── test_linkedin_composer_send.py
│
├── archive/
│   ├── config_backups/
│   ├── legacy/
│   └── scripts/
│       └── obsolete_msft_test_flow.py
│
└── logs/
    ├── email/                           # pending.log, sent.log, summary.log
    ├── linkedin/browser/                # Shared Playwright profile
    └── companies/<Company>/
        ├── people.csv
        ├── job_applications.csv         # from merge tool (optional)
        ├── position_*.csv               # from --extract-names
        ├── screenshot_msgs/
        ├── recruiter_outreach.csv       # dom_outreach log
        ├── linkedin_outreach_log.csv    # screenshot --send log (all attempts)
        └── browser/                     # per-company profile (if used)
```

---

## Configuration

### `variables.env`

| Variable | Purpose |
|----------|---------|
| `SENDER_EMAIL`, `PASSWORD_EMAIL` | Gmail UI login |
| `RESUME_LINK` | Email & LinkedIn templates |
| `LINKEDIN_EMAIL`, `LINKEDIN_PASSWORD` | LinkedIn login |
| `LINKEDIN_OUTREACH_SEARCH_URL` | People search URL (paste from browser) |
| `OPENAI_API_KEY`, `OPENAI_API_KEY_2`, … | Vision / thread checks |

Do not commit real secrets.

### `config/settings.py`

| Setting | Purpose |
|---------|---------|
| `SLOW_FACTOR` | Scales all waits (1 = normal) |
| `REPEAT_ALLOWED` | Skip prior sends via `logs/email/sent.log` when `logs/companies/<company>/` exists |
| `OUTREACH_FOLLOWUP_DAYS` | Skip LinkedIn send if you messaged within N days (default 7) |
| `OUTREACH_LOG_RECONTACT_DAYS` | Skip if `linkedin_outreach_log.csv` shows sent/skipped_recent within N days (default 7) |
| `OUTREACH_USE_PROFILE_VISION` | Screenshot profile + ChatGPT before send (default True) |
| `REENGAGE_MIN_DAYS`, `REENGAGE_COOLDOWN_DAYS`, `REENGAGE_MAX_PER_SESSION` | Ghosted inbox re-engage: min idle days, log cooldown, session cap |
| `REENGAGE_DELAY_MIN_SECONDS` / `REENGAGE_DELAY_MAX_SECONDS` | Pause between re-engage sends (default 20–60) |
| `OUTREACH_CANDIDATE_BRIEF` | Facts ChatGPT uses when drafting messages |
| `linkedin/prompt_style.py` | Humanizer-style DM rules injected into ChatGPT message prompts |
| `LINKEDIN_OUTREACH_COMPANY`, `LINKEDIN_OUTREACH_ROLE` | Defaults for outreach CLIs |
| `LINKEDIN_OUTREACH_PAGES`, `LINKEDIN_OUTREACH_MAX_PER_SESSION` | Page count & send cap |
| `LINKEDIN_OUTREACH_START_PAGE` | First results page when resuming (e.g. `2` after page 1 is done) |

Search URL order: **`variables.env`** → fallback in `settings.py`.

### Template placeholders

**Email:** `{first_name}`, `{company}`, `{role}`, `{role_display}`, `{resume_link}`, `{job_id}`, `{job_ids}`

**LinkedIn:** `{first_name}`, `{company}`, `{role}`, `{resume_link}`

---

## Gmail

### `data/job_applications.csv`

Header:

```csv
name,email,company,role,job_id
```

Examples:

```csv
Erika Williams,erika@company.com,OpenAI,Product Manager,1234
Sara Kim,sara@company.com,Meta,"Product Manager, Customer Success",5678
Noah Patel,noah@company.com,Uber,"PM, Data Scientist","1111, 2222"
```

- Multiple roles: one `job_id`, empty, or one id per role (comma/semicolon separated).
- Quote fields that contain commas.

### Logs

| Path | Content |
|------|---------|
| `logs/email/sent.log` | Successful sends |
| `logs/email/pending.log` | Failures |
| `logs/email/summary.log` | Run summary |
| `logs/companies/<Company>/people.csv` | Per-company contact lists |

### Browser

Install **Google Chrome** and open it once before the first Gmail run.

---

## LinkedIn screenshot outreach

1. Run your **People** search on LinkedIn (company, geo, keywords).
2. Copy the URL into `variables.env` as `LINKEDIN_OUTREACH_SEARCH_URL`.
3. Run:

```bash
python3.11 linkedin_screenshot_outreach.py --company Microsoft --pages 3
python3.11 linkedin_screenshot_outreach.py --company Microsoft --pages 3 --send --max-sends 10
# Resume at page 2: set LINKEDIN_OUTREACH_START_PAGE=2 in variables.env (and page=2 in search URL), or:
python3.11 linkedin_screenshot_outreach.py --company Microsoft --pages 3 --start-page 2 --send
```

**Outputs**

| Path | Content |
|------|---------|
| `logs/companies/<Company>/screenshot_msgs/messages_to_copy.md` | Generated messages |
| `logs/companies/<Company>/screenshot_msgs/send_summary.md` | Sent / skipped / failed (with `--send`) |
| `logs/companies/<Company>/screenshot_msgs/profile_checks/` | Profile screenshots for ChatGPT skip/personalize |
| `logs/companies/<Company>/screenshot_msgs/thread_checks/` | Thread screenshots for vision |
| `logs/companies/<Company>/linkedin_outreach_log.csv` | Per-person send/skip/fail history (checked before each `--send`) |

**Useful flags**

```bash
--company Google --role "Software Engineering"
--url "https://www.linkedin.com/search/results/people/?..."
--use-vision              # ChatGPT per screenshot (default: DOM + templates)
--screenshots-only
--debug-login
--otp 123456
```

With `--send`: checks `linkedin_outreach_log.csv` first (skip if already sent within `OUTREACH_LOG_RECONTACT_DAYS`), then opens each **profile URL** → profile **ChatGPT** → thread check → send. Every attempt is appended to the log (`sent`, `failed`, `skipped_*`). Use `--no-profile-vision` for template-only. `--force-send` bypasses the thread vision check; `--force-resend` bypasses the outreach log check.

---

## LinkedIn DOM outreach

```bash
python3.11 linkedin_dom_outreach.py --company Microsoft --pages 3
python3.11 linkedin_dom_outreach.py --dry-run
python3.11 linkedin_dom_outreach.py --force
python3.11 linkedin_dom_outreach.py --follow-up-only
```

Log: `logs/companies/<Company>/recruiter_outreach.csv`

---

## LinkedIn ghosted re-engagement (inbox-only)

Re-opens **messaging inbox** threads where you sent the last message, the recipient never replied, and last activity is at least **7 days** ago. Messages are curious, role-specific questions (engineering managers, senior/staff, principal, recruiters)—not job applications, referrals, or “just following up” copy.

**Eligibility (include all):**

- 1st-degree connection (Message available on profile)
- Last message is yours; no inbound reply after it
- Last activity ≥ `REENGAGE_MIN_DAYS` (default 7)
- Headline matches engineering or recruiting keywords

**Skipped when:** active thread under 7d; re-engaged in past `REENGAGE_COOLDOWN_DAYS` (30); declined; recent job/referral ask in your outbound; ongoing discussion; re-engage template already in thread; blocked names (`LINKEDIN_OUTREACH_SKIP_NAMES`).

```bash
# Preview eligible threads + message drafts (no send)
python3.11 linkedin_reengage.py --dry-run --max-sends 100

# Send up to 100 per session, 20–60s between sends
python3.11 linkedin_reengage.py --send --max-sends 100

# Overrides
python3.11 linkedin_reengage.py --send --min-days 10 --cooldown-days 30 --inbox-limit 500
python3.11 linkedin_reengage.py --send --force-resend   # bypass 30-day log cooldown (testing)
```

**Outputs**

| Path | Content |
|------|---------|
| `logs/linkedin/reengage_log.csv` | Per-thread send/skip (30-day cooldown for `sent`) |
| `logs/linkedin/reengage_previews.md` | Dry-run message previews |
| `logs/linkedin/reengage/` | Profile screenshots + `reengage_failures/` |

Success metric: **reply** (tracked manually in v1; not auto-detected).

Settings in `config/settings.py`: `REENGAGE_*` (min days, cooldown, max per session, delays, inbox scroll cap).

---

## Merge tool

After `send_email.py --extract-names`, merge name files into a Gmail-ready CSV:

```bash
python3 tools/merge_linkedin_names_to_jobs.py Microsoft logs/companies/Microsoft
python3 tools/merge_linkedin_names_to_jobs.py Microsoft logs/companies/Microsoft --multi-email
python3 tools/merge_linkedin_names_to_jobs.py Microsoft logs/companies/Microsoft --clean
```

Writes `logs/companies/<Company>/job_applications.csv` and deletes merged `position_*.csv` files.

Copy rows into `data/job_applications.csv` when ready to email.

---

## Anti-spam

| Area | Behavior |
|------|----------|
| Gmail | Random delays, template rotation, optional breaks |
| Gmail | `REPEAT_ALLOWED=False` filters using `logs/email/sent.log` |
| LinkedIn | Per-page caps, delays between actions |
| LinkedIn send | Steady keyboard typing; thread vision skip within N days |

---

## Switching companies

1. Update `LINKEDIN_OUTREACH_SEARCH_URL` in `variables.env`.
2. Pass `--company Stripe` (logs → `logs/companies/Stripe/`).
3. Optional default: `LINKEDIN_OUTREACH_COMPANY` in `config/settings.py`.

Company-specific **email** bodies: `config/templates/<company>/` (wired for Google, Stripe, Databricks, Adobe).

---

## Troubleshooting

| Issue | Fix |
|-------|-----|
| `ModuleNotFoundError: playwright` | `pip3 install -r requirements.txt && playwright install chromium`, or use `python3.11` (Homebrew `python3` may be 3.14 without deps). Entry scripts auto-switch to `python3.11` when installed. |
| LinkedIn script fails to import | Run from repo root (`Mailer/` folder) |
| Sends to people you already messaged | Use `--send` (thread check); lower risk with `OUTREACH_FOLLOWUP_DAYS` |
| `Message button not found` | LinkedIn UI changed or profile not messageable; try `--pages 1 --max-sends 1` |
| Empty preview | Check `data/job_applications.csv` exists and has data rows |

**Verify setup (no browser):**

```bash
python3 send_email.py --preview --rows 1
python3.11 linkedin_screenshot_outreach.py --help
python3.11 linkedin_dom_outreach.py --help
python3 tools/merge_linkedin_names_to_jobs.py
```
