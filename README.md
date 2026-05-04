# Mailer (Mail-Only)

Automated Gmail sender for job outreach.  
This branch is configured for **email sending only**.

## What To Edit

You only need these files:
- `variables.env` - sender credentials and resume link
- `data/jobs.csv` - recipients and job details
- `user/config.py` - email templates and send behavior

## Setup

From the `Mailer` folder (the one with `send_email.py`):

```bash
pip3 install -r requirements.txt
```

## Configuration

Set `variables.env`:

```env
SENDER_EMAIL=your.email@gmail.com
PASSWORD_EMAIL=your_gmail_password
RESUME_LINK=https://link-to-your-resume.pdf
```

Notes:
- Uses Gmail web UI automation, so OTP/verification can appear.
- Use a regular Gmail account with browser login access.

## jobs.csv Format

Header must be:

```csv
name,email,company,role,job_id
```

Examples:

```csv
Erika Williams,erika@company.com,OpenAI,Software Engineer,1234
Carlos Johnson,carlos@company.com,Airbnb,Software Engineer,
Sara Kim,sara@company.com,Meta,"Software Engineer, Backend Engineer","5678, 9012"
```

Rules:
- `job_id` can be empty.
- Multiple roles are allowed (comma-separated in quotes).
- Multiple job IDs are allowed (comma or semicolon separated).
- Multiple recipient emails per row are allowed (comma or semicolon separated).

## Email Templates

Edit `JOB_TEMPLATES` in `user/config.py`.

Supported placeholders:
- `{first_name}`
- `{company}`
- `{role}`
- `{role_display}`
- `{resume_link}`
- `{job_id}`
- `{job_ids}`

Useful settings in `user/config.py`:
- `AUTOMATIC_CONTINUE`
- `VERIFICATION_WAIT_SECONDS`
- `REPEAT_ALLOWED`
- `MULTI_EMAIL_STRATEGY`

## Run

Send emails:

```bash
python3 send_email.py
```

What happens:
- Opens Gmail in browser
- Logs in with `variables.env` credentials
- Sends one row at a time from `data/jobs.csv`
- Rotates templates and applies pacing delays
- Writes status logs in `logs/`

## Logs

- `logs/sent.log` - sent entries
- `logs/pending.log` - failed or pending entries
- `logs/summary.log` - run summary
