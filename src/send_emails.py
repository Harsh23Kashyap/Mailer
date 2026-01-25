import smtplib
import csv
import time
import random
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
import config

# ======================
# EMAIL BUILDER
# ======================
def _safe_get(row, key, default=""):
    """Safely get value from row, handling None values."""
    value = row.get(key)
    if value is None:
        return default
    return str(value).strip() if value else default

def build_email(row, index):
    # Handle None values safely - automatically converts None to empty string
    name = _safe_get(row, "name") or "Candidate"
    
    if config.MODE == "COLLEGE":
        university = _safe_get(row, "university") or "your university"
        last_name = name.split()[-1] if name else "Professor"
        
        # Randomly select template to avoid detection patterns
        templates = config.COLLEGE_TEMPLATES
        template = random.choice(templates)
        
        # Format subject (handles both with and without placeholders)
        try:
            subject = template["subject"].format(university=university)
        except KeyError:
            # Subject has no placeholders, use as-is
            subject = template["subject"]
        
        body = template["body"].format(
            last_name=last_name,
            university=university,
            resume_link=config.RESUME_LINK
        )
    else:  # JOB MODE
        # Handle None values safely
        company = _safe_get(row, "company") or "your company"
        
        # Handle multiple roles and job IDs
        # Automatically handles: missing fields, empty strings, None values, and multiple comma-separated values
        role_str = _safe_get(row, "role")
        job_id_str = _safe_get(row, "job_id")
        
        # Split and process roles (handles empty strings and multiple comma-separated values)
        roles = [r.strip() for r in role_str.split(",") if r.strip()] if role_str else []
        job_ids = [j.strip() for j in job_id_str.split(",") if j.strip()] if job_id_str else []
        
        # Build role display parts
        # If no roles provided, use default
        if not roles:
            roles = ["Software Engineering"]
        
        role_parts = []
        for i in range(len(roles)):
            role_name = roles[i]
            # Get corresponding job_id if available, otherwise use empty string
            jid = job_ids[i] if i < len(job_ids) and job_ids[i] else ""
            
            # AUTOMATIC HANDLING:
            # - If job_id is missing/empty: Only show role name (e.g., "Frontend Developer")
            # - If job_id exists: Show role with job_id (e.g., "Software Engineer (12345)")
            # - Multiple roles: Handles comma-separated values (e.g., "Engineer, Developer")
            # - Multiple job_ids: Matches job_ids to roles by index
            if jid:
                role_parts.append(f"{role_name} ({jid})")
            else:
                role_parts.append(role_name)
        
        # Join roles
        if len(role_parts) > 1:
            role_display = ", ".join(role_parts[:-1]) + " and " + role_parts[-1]
        else:
            role_display = role_parts[0]
            
        # Randomly select template to avoid detection patterns
        templates = config.JOB_TEMPLATES
        template = random.choice(templates)
        
        subject = template["subject"].format(
            role_display=role_display,
            company=company
        )
        
        first_name = name.split()[0] if name else "there"
        body = template["body"].format(
            first_name=first_name,
            role_display=role_display,
            company=company,
            resume_link=config.RESUME_LINK
        )
    return subject, body

# ======================
# SEND EMAIL
# ======================
def send_email(server, email, subject, body):
    msg = MIMEMultipart()
    msg["From"] = config.SENDER_EMAIL
    msg["To"] = email
    msg["Subject"] = subject

    msg.attach(MIMEText(body, "plain"))
    server.send_message(msg)

# ======================
# MAIN
# ======================
def main():
    csv_file = config.DATA_DIR / ("professors.csv" if config.MODE == "COLLEGE" else "jobs.csv")
    pending_log = config.LOGS_DIR / "pending.log"
    sent_log = config.LOGS_DIR / "sent.log"
    
    with smtplib.SMTP(config.SMTP_SERVER, config.SMTP_PORT) as server:
        server.starttls()
        server.login(config.SENDER_EMAIL, config.APP_PASSWORD)

        with open(csv_file, newline="", encoding="utf-8") as file:
            reader = csv.DictReader(file)

            for i, row in enumerate(reader):
                # Handle None values safely
                name = _safe_get(row, "name")
                email = _safe_get(row, "email")

                if not email or "@" not in email:
                    with open(pending_log, "a") as f:
                        f.write(f"{name or 'Unknown'} — email missing\n")
                    continue

                try:
                    subject, body = build_email(row, i)
                    send_email(server, email, subject, body)
                    
                    print(f"✅ Sent: {name or 'Unknown'} ({email})")

                    with open(sent_log, "a") as f:
                        if config.MODE == "COLLEGE":
                            univ = _safe_get(row, "university") or "Unknown"
                            f.write(f"{name},{email},{univ}\n")
                        else:
                            comp = _safe_get(row, "company") or "Unknown"
                            role = _safe_get(row, "role") or "Unknown"
                            f.write(f"{name},{email},{comp},{role}\n")

                    # Random delay between emails to avoid detection
                    delay = random.uniform(config.SEND_DELAY_MIN_SECONDS, config.SEND_DELAY_MAX_SECONDS)
                    time.sleep(delay)

                except Exception as e:
                    print(f"❌ Failed: {name} ({email}) — {e}")
                    with open(pending_log, "a") as f:
                        f.write(f"{name},{email},error\n")


if __name__ == "__main__":
    main()
