import os
from dotenv import load_dotenv
from pathlib import Path

PROJECT_ROOT = Path(__file__).parent.parent
load_dotenv(PROJECT_ROOT / "variables.env")

# ======================
# FILE PATHS
# ======================
DATA_DIR = PROJECT_ROOT / "data"
LOGS_DIR = PROJECT_ROOT / "logs"
SCREENSHOTS_DIR = PROJECT_ROOT / "screenshots"

# ======================
# MODE CONFIG
# ======================
MODE = "JOB"  # Options: "COLLEGE", "JOB"

# ======================
# SMTP CONFIG
# ======================
SMTP_SERVER = "smtp.gmail.com"
SMTP_PORT = 587
SENDER_EMAIL = os.getenv("SENDER_EMAIL")
APP_PASSWORD = os.getenv("APP_PASSWORD")
PASSWORD_EMAIL = os.getenv("PASSWORD_EMAIL")

# ======================
# PACING CONFIG
# ======================
SEND_DELAY_MIN_SECONDS = 8
SEND_DELAY_MAX_SECONDS = 15

BREAK_AFTER_EMAILS_MIN = 5
BREAK_AFTER_EMAILS_MAX = 10
BREAK_DURATION_MIN_SECONDS = 30
BREAK_DURATION_MAX_SECONDS = 65

FIELD_DELAY_MIN_SECONDS = 0.8
FIELD_DELAY_MAX_SECONDS = 2.0
BEFORE_BODY_DELAY_MIN_SECONDS = 1.5
BEFORE_BODY_DELAY_MAX_SECONDS = 4.0
BEFORE_SEND_DELAY_MIN_SECONDS = 2.0
BEFORE_SEND_DELAY_MAX_SECONDS = 5.0

INBOX_SCROLL_PROBABILITY = 0.3

# ======================
# LOGIN CONFIG
# ======================
AUTOMATIC_CONTINUE = True
AUTOMATIC_CONTINUE_DELAY_SECONDS = 10

# ======================
# SCHEDULING CONFIG
# ======================
# To schedule emails in Gmail:
# 1. Set ENABLE_SCHEDULING = True
# 2. Set SCHEDULE_DATE = "YYYY-MM-DD" (e.g., "2024-12-25") or None for today
# 3. Set SCHEDULE_TIME = "HH:MM" in 24-hour format (e.g., "14:30") or None for default (1 hour from now)
# 
# Examples:
#   - Schedule for today at 2:30 PM: ENABLE_SCHEDULING=True, SCHEDULE_DATE=None, SCHEDULE_TIME="14:30"
#   - Schedule for Dec 25 at 9:00 AM: ENABLE_SCHEDULING=True, SCHEDULE_DATE="2024-12-25", SCHEDULE_TIME="09:00"
#   - Send immediately: ENABLE_SCHEDULING=False (or leave as False)
ENABLE_SCHEDULING = True
SCHEDULE_DATE = "2024-01-15"
SCHEDULE_TIME = "21:45"

# ======================
# LINKS & TEMPLATE DATA
# ======================
RESUME_LINK = os.getenv("RESUME_LINK")

# ======================
# COLLEGE TEMPLATES
# ======================
COLLEGE_TEMPLATES = [
    {
        "subject": "Research Internship Inquiry at {university}",
        "body": """Dear Professor {last_name},

My name is John Doe, and I am currently a third-year undergraduate student in Computer Science. I am writing to inquire about possible research internship opportunities in your group at {university}.

I am passionate about artificial intelligence and machine learning, and I have completed relevant coursework and several small research projects in these fields. I would be grateful for any opportunity to assist with your current research work and to learn from your expertise.

I have attached my resume for your reference:
{resume_link}

Thank you for your time and consideration.

Best regards,
John Doe
"""
    },
    {
        "subject": "Interest in Joining Your Research Group",
        "body": """Dear Professor {last_name},

I hope this email finds you well. I am reaching out to express my interest in joining your laboratory as a research intern at {university}. I am currently pursuing my Bachelor’s degree in Electrical Engineering and have a keen interest in robotics and embedded systems.

I am eager to gain hands-on experience working with your team and am willing to contribute in any way possible. Please let me know if there are any current internship or volunteer opportunities available.

My resume can be viewed here:
{resume_link}

Thank you, and I look forward to your response.

Sincerely,
John Doe
"""
    },
    {
        "subject": "Seeking Research Internship Opportunity",
        "body": """Dear Professor {last_name},

I am an undergraduate student majoring in Physics and am interested in applying for an internship in your research group at {university}. I have completed coursework in quantum mechanics and have experience with MATLAB and Python.

If you have any available positions or ongoing projects I could contribute to, I would be delighted to discuss how I might be involved. I have provided my resume below for your reference:
{resume_link}

Thank you for considering my application.

Kind regards,
John Doe
"""
    }
]

# ======================
# JOB TEMPLATES
# ======================
JOB_TEMPLATES = [
    {
        "subject": "Application for {role_display} at {company}",
        "body": """Dear {first_name},

I am writing to apply for the {role_display} position at {company}. I recently graduated with a degree in Computer Engineering and have completed internships focusing on software development and data analysis.

My skills include Python, Java, and SQL, and I am eager to contribute to {company} as part of your engineering team.

You can review my resume here: {resume_link}

Thank you for your consideration.

Best regards,
John Doe
"""
    },
    {
        "subject": "{role_display} Position – Application",
        "body": """Hello {first_name},

I hope this message finds you well. I am contacting you regarding the {role_display} opening at {company}. I have a strong background in web development and previous experience as a summer intern at TechSolutions.

I would appreciate the opportunity to discuss how my skills fit your team. My resume is attached here:
{resume_link}

Looking forward to hearing from you.

Best,
John Doe
"""
    },
    {
        "subject": "Interested in {company} ({role_display}) Opportunity",
        "body": """Dear {first_name},

I recently came across the {role_display} opening at {company} and would like to express my interest in the role. My background includes data science and backend development, and I am confident I can bring value to your organization.

Please find my resume here: {resume_link}

Thank you very much for your time.

Sincerely,
John Doe
"""
    }
]