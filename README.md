# Mailer

## TLDR
A multi-mode automated email script for research internships and job applications with anti-spam features like template rotation and pacing.

---

## Setup Guide

### 1. Environment Configuration
Create a file named `variables.env` in the root directory (this file is ignored by git for security). Use the following format:

```env
SENDER_EMAIL=your.email@gmail.com
APP_PASSWORD=your_16_char_app_password
RESUME_LINK=https://link-to-your-resume.pdf
```

### 2. Getting your SENDER_EMAIL
This is your standard Gmail address.
- Use an established account you normally use.
- **Note:** Older accounts have a better reputation with spam filters.

### 3. Generating your APP_PASSWORD (CRITICAL)
This is **NOT** your regular Gmail password. You must generate a unique 16-character code.

#### ✅ Prerequisites
*   You must have a Google account.
*   **2-Step Verification** must be enabled.

#### 🔐 Enable 2-Step Verification
1.  Go to: [Google Security Settings](https://myaccount.google.com/security)
2.  Under “Signing in to Google”, turn **ON** 2-Step Verification.
3.  Complete the setup (phone or authenticator).
*⚠️ You cannot create app passwords without this.*

#### 🔑 Create the App Password
1.  Go to: [App Passwords](https://myaccount.google.com/apppasswords)
2.  Sign in if prompted.
3.  **Select App:** Mail
4.  **Select Device:** Other (Custom) -> Name it something like "Research SMTP".
5.  Click **Generate**.
6.  Google will show a 16-character password (e.g., `abcd efgh ijkl mnop`).
7.  **Remove the spaces** and paste it into your `variables.env` file.
*⚠️ Save this somewhere safe — Google will NOT show it again.*

---

## How to Use

## Browser Setup (for Gmail UI automation)
If you use the Gmail UI automation script (`src/check.py`), you need a regular web browser installed.

### Recommended browser: Google Chrome
- **Download**: `https://www.google.com/chrome/`
- **Install**:
  - **Mac**: Download → open the `.dmg` → drag **Google Chrome** into **Applications**
  - **Windows**: Download → run the installer → follow the prompts

### Quick check
Open **Google Chrome** once after installing (this helps the automation detect it correctly).

### 1. Prepare your Data
The script uses different CSV files depending on the mode:
- **College Mode:** Edit `professors.csv` (Columns: `name,email,university`)
- **Job Mode:** Edit `jobs.csv` (Columns: `name,email,company,role,job_id`)

### 2. Configure the Mode
Open `src/config.py` and set the `MODE` variable:
```python
MODE = "COLLEGE"  # For research internships
# OR
MODE = "JOB"      # For job applications
```

## Config Guide (`src/config.py`)
This file controls **what kind of emails** you send and **how fast** you send them.

### Most important settings
- **MODE**
  - `MODE = "JOB"` → uses `data/jobs.csv`
  - `MODE = "COLLEGE"` → uses `data/professors.csv`

- **Delays (anti-spam pacing)**
  - **You usually don’t need to touch these. Leave them as-is** unless you know what you’re doing.
  - `SEND_DELAY_MIN_SECONDS` / `SEND_DELAY_MAX_SECONDS`: random wait between each email
  - `BREAK_AFTER_EMAILS_MIN` / `BREAK_AFTER_EMAILS_MAX`: take a break every N emails
  - `BREAK_DURATION_MIN_SECONDS` / `BREAK_DURATION_MAX_SECONDS`: how long the break is

- **Resume link**
  - `RESUME_LINK` is read from `variables.env`

### If you use the Gmail UI automation (`src/check.py`)
- **AUTOMATIC_CONTINUE**
  - `AUTOMATIC_CONTINUE = True` → after login/OTP step, it auto-continues after 10 seconds
  - `AUTOMATIC_CONTINUE = False` → it waits until you press Enter
  - `AUTOMATIC_CONTINUE_DELAY_SECONDS = 10` → change the countdown time

- **ENABLE_SCHEDULING / SCHEDULE_DATE / SCHEDULE_TIME**
  - Scheduling is currently **disabled in code** (commented out in `src/check.py`) because it was unreliable.
  - You can still keep these values in `src/config.py` for later.

### 3. Run the Script
Install dependencies first:
```bash
pip install python-dotenv
```
Then execute:
```bash
python3 src/send_emails.py
```

### ⚙️ Anti-Spam Features
- **Pacing:** Controlled delay between emails (configured in `config.py`).
- **Rotation:** Automatically cycles through 3 different email templates to avoid signature detection.
- **Logging:** All sent emails are logged in `sent.log`, and failures are recorded in `pending.log`.
# Mailer
