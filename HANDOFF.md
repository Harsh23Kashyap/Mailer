# Handoff
> Written: 2026-06-27 | Branch: other_v1/only-jobs | Dir: /Users/harshkashyap/Projects/Personal/Mailer/Mailer

## Goal
Run a Databricks Backend SDE 2 (P-928, Bengaluru) email outreach campaign: 73 contacts in CSV, company-specific plain-text templates, Gmail UI automation via `python3 main.py email`.

## Current state
- **Done:** Full codebase read; Databricks contacts assembled (60 from people.csv + 4 TA + 11 recruiters + 7 EMs, minus duplicates = 73 rows); role set to `Software Engineer (Backend - SDE 2)`; Databricks templates rewritten for backend infra role; clean-slop/humanizer pass (no em dashes); all `**bold**` removed for Gmail reliability; knowledge graph updated.
- **In progress:** Email send run active — first success: `renate.leknes@databricks.com` (see terminal). ~72 remaining if run continues without interruption.
- **Blocked:** None.

## Decisions made
| Decision | Why | Alternatives rejected |
|----------|-----|----------------------|
| Plain text templates (no `**bold**`) | Gmail `_type_formatted_body` Cmd+B typing broke formatting in sent emails | Keep markdown bold (unreliable in compose) |
| `job_applications.csv` is send source | `JOBS_CSV` in environment.py points here, not jobs.csv | Only updating jobs.csv (would not send) |
| Backend-focused copy for P-928 | Job posting is platform infra / distributed systems, not Lakeflow Connect frontend | Old Lakeflow/React templates |
| Skip contacts without Apollo emails | No guessing emails for "Access email" rows | Email pattern guessing |
| Sync jobs.csv + job_applications.csv | User edits jobs.csv; send reads job_applications.csv | Single file only |

## Open questions
- [ ] Unknown: Did full 73-email batch complete? — check `logs/email/sent.log` and `summary.log`
- [ ] Hunch: Ravi Kumar (`ravi.kumar@dreamplug.in`) may bounce — non-Databricks domain
- [ ] Unknown: User may want Apollo contacts with hidden emails added later — need manual emails

## Blockers & dependencies
| What | Who/Where | Status |
|------|-----------|--------|
| Gmail login / 2FA | User in browser during send | required each session |
| `variables.env` secrets | Local file | must exist |
| SeleniumBase headed Chrome | Local machine | running during send |

## Environment
- **Branch:** other_v1/only-jobs
- **Uncommitted changes:** Modified send_email.py, databricks templates, config, linkedin reengage files; untracked data/, palantir templates, scripts
- **Recent commits:** c38a275 docs(cli), 1088894 refactor(cli), 5bd9817 re-engage
- **Build status:** not applicable
- **Test status:** not run
- **Active processes:** `python3 main.py email` may still be running in terminal 3

## What worked
- `python3 main.py email --preview --rows 3` (note: `--rows 3` not positional `3`)
- Plain text Databricks templates render cleanly in Gmail (innerText body fill succeeded)
- Importing Apollo contacts with email dedup via Python csv script
- Company routing: `"databricks" in company` picks `JOB_TEMPLATES_DATABRICKS`

## What didn't work
- `python3 main.py email --preview 3` — positional `3` rejected; must use `--rows 3`
- `**bold**` markdown in templates — Gmail formatted typing produced broken output
- Em dashes in template prose — removed per user request

## Commands
```bash
# Preview templates (no browser)
python3 main.py email --preview --rows 3

# Send all rows in job_applications.csv
python3 main.py email

# Check send progress
tail -20 logs/email/sent.log
tail -5 logs/email/summary.log
```

## Key files
| File | Why It Matters |
|------|---------------|
| data/job_applications.csv | **Send list** — 73 Databricks P-928 contacts (gitignored) |
| data/jobs.csv | User-edited mirror of send list — keep in sync |
| config/templates/databricks/templates.py | Plain-text email bodies (3 template variants) |
| cli/email/send_email.py | Gmail Selenium send loop, template routing, body fill |
| config/environment.py | `JOBS_CSV` path, credentials, log paths |
| variables.env | Gmail/LinkedIn/OpenAI secrets (gitignored) |
| logs/companies/Databricks/people.csv | Original 60-contact source list |
| .claude/knowledge_graph.md | Updated codebase graph (gitignored) |

## External links
None.

## Memory snapshot
None.

## Persistent context
- Knowledge graph: `.claude/knowledge_graph.md`
- Brainstorm note: `.claude/brainstorm-history.md` (LinkedIn send reliability decisions, 2026-05-28)

## Next steps
1. Confirm email batch completion — verify: `wc -l logs/email/sent.log` and compare to 73 Databricks sends in this run
2. Review `logs/email/pending.log` for failures — verify: no new `send_button_failed` rows for Databricks
3. Remove or fix `ravi.kumar@dreamplug.in` if bounce — verify: row absent or updated in both CSVs
4. If user adds more Apollo contacts, append to both `jobs.csv` and `job_applications.csv` with dedup by email
5. Optional: file-organiser cleanup (~220MB log archives) — was proposed but not executed; await user approval
