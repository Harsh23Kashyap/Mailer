# Mailer (Beginner Guide)

This project sends job emails from Gmail using data in a CSV file.

## 1) Install once

Open terminal inside the `Mailer` folder (where `send_email.py` exists), then run:

```bash
pip3 install -r requirements.txt
```

## 2) Add your details

Open `variables.env` and set:

```env
SENDER_EMAIL=your.email@gmail.com
PASSWORD_EMAIL=your_gmail_password
RESUME_LINK=https://link-to-your-resume.pdf
```

## 3) Add people to email

Open `data/jobs.csv`.

Header must be:

```csv
name,email,company,role,job_id
```

Example rows:

```csv
Erika Williams,erika@company.com,OpenAI,Software Engineer,1234
Carlos Johnson,carlos@company.com,Airbnb,Software Engineer,
```

## 4) (Optional) Edit email text

Open `user/config.py` and edit `JOB_TEMPLATES` if you want different wording.

## 5) Run sender

```bash
python3 send_email.py
```

## What the script does

- Opens Gmail in browser
- Logs in using `variables.env`
- Sends emails from `data/jobs.csv` one by one
- Saves logs in `logs/`

## Logs

- `logs/sent.log` -> emails sent
- `logs/pending.log` -> failed/pending
- `logs/summary.log` -> run summary
