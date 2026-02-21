# Mailer

## TLDR
A multi-mode automated email script for research internships and job applications with anti-spam features like template rotation and pacing.

---

## Setup Guide 

You only need to touch **two files**:
- `user/config.py` → change the **email text** and **auto-continue** behavior
- `data/jobs.csv` → change the **list of people / jobs**

Everything else is code. You don’t need to edit other files.

### 1. Where to run commands

1. Open a terminal.
2. Go to the `Mailer` folder (the one that contains `send_email.py`):

```bash
cd /path/to/Mailer

# Example on Mac if you unzipped/cloned into Downloads:
cd ~/Downloads/Mailer
```

3. Install the Python packages (run this once) from inside the `Mailer` folder:

```bash
pip install -r requirements.txt
# or
pip3 install -r requirements.txt
```

All commands below assume you are **inside** the `Mailer` folder.

### 2. Basic configuration (your email + resume link)

Simplest option: use the `variables.env` file in the **Mailer** folder (`Mailer/variables.env`) with this format:

```env
SENDER_EMAIL=your.email@gmail.com
PASSWORD_EMAIL=your_gmail_password_for_ui_login
RESUME_LINK=https://link-to-your-resume.pdf
```

### 2. Getting your SENDER_EMAIL
This is your standard Gmail address.
- Use an established account you normally use.
- **Note:** Older accounts have a better reputation with spam filters.

### 3. About passwords (UI automation)
This automation logs in via the Gmail web UI, so it uses your **regular Gmail password** (`PASSWORD_EMAIL`) and may require OTP/verification.

#### ✅ Prerequisites
*   You must have a Google account.
*   You may be asked for OTP/verification during login.

---

## How to Use

## Browser Setup (for Gmail UI automation)
If you use the Gmail UI automation script (`send_email.py`), you need a regular web browser installed.

### Recommended browser: Google Chrome
- **Download**: `https://www.google.com/chrome/`
- **Install**:
  - **Mac**: Download → open the `.dmg` → drag **Google Chrome** into **Applications**
  - **Windows**: Download → run the installer → follow the prompts

### Quick check
Open **Google Chrome** once after installing (this helps the automation detect it correctly).

### 1. Prepare your Data
Edit `data/jobs.csv` (Columns: `name,email,company,role,job_id`)

### 2. Edit the email text (`user/config.py`)

- Open `user/config.py` in any text editor.
- There are **3 templates** under `JOB_TEMPLATES`. You can safely edit the text.
- You can use these placeholders and they will be filled from `data/jobs.csv`:
  - `{first_name}` – first name from the `name` column
  - `{company}` – from the `company` column
  - `{role_display}` – roles (plus job id(s) if present)
  - `{resume_link}` – from `variables.env`
  - `{job_id}` / `{job_ids}` – job ids (can be empty)

You can also change:
- `AUTOMATIC_CONTINUE` (True/False)
- `AUTOMATIC_CONTINUE_DELAY_SECONDS` (how long to wait before auto-continue)
- `REPEAT_ALLOWED`:
  - `True` = send every row in `data/jobs.csv`
  - `False` = clean `data/jobs.csv` before send by removing people already contacted (company-scoped, based on `logs/sent.log`, only when `logs/<company>/` exists)

### 3. Preview your emails (recommended)

To **see exactly what will be sent**, without sending anything:

```bash
python3 send_email.py --preview --rows 3
```

- This prints how each template looks for the first 3 rows in `data/jobs.csv`.
- If there is a problem with commas or job ids, it will tell you what to fix.

### 4. Send the emails

When you’re happy with the preview, run:

```bash
python3 send_email.py
```

The script will:
- open Gmail in a browser
- log you in
- send emails one by one with pauses in between

---

## `data/jobs.csv` examples (what is allowed)

The header row must be:

```csv
name,email,company,role,job_id
```

### 1. Single role, single job id

```csv
Erika Williams,erika@company.com,OpenAI,Product Manager,1234
```

### 2. Single role, no job id

```csv
Carlos Johnson,carlos@company.com,Airbnb,Product Manager,
```

### 3. Multiple roles, one shared job id

```csv
Sara Kim,sara@company.com,Meta,"Product Manager, Customer Success Manager",5678
```

### 4. Multiple roles, matching multiple job ids

```csv
Noah Patel,noah@company.com,Uber,"Product Manager, Data Scientist","1111, 2222"
```

Rules:
- If there are **multiple roles**:
  - `job_id` may be **empty**
  - **one** job id is ok (it will be reused for all roles)
  - or you can provide the **same number of job ids** as roles
- Job ids can be separated by **comma** or **semicolon**:
  - `"1111, 2222"` or `"1111;2222"`
- If a field contains commas, always wrap it in **double quotes**, like:
  - `"Product Manager, Customer Success Manager"`

### ⚙️ Anti-Spam Features
- **Pacing:** Controlled delay between emails (configured in `user/config.py`).
- **Rotation:** Automatically cycles through 3 different email templates to avoid signature detection.
- **Logging:** All sent emails are logged in `sent.log`, and failures are recorded in `pending.log`.
# Mailer
