import csv
import os
import smtplib
import sys
import time
from datetime import datetime
from email.mime.application import MIMEApplication
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from pathlib import Path
from dotenv import load_dotenv

# Ensure immediate console output in terminal
try:
    sys.stdout.reconfigure(line_buffering=True)
except Exception:
    pass

load_dotenv()

BASE_DIR = Path(__file__).resolve().parent
CONTACTS_CSV = BASE_DIR / "hr_contacts.csv"
TEMPLATE_DIR = BASE_DIR / "templates"
SUBJECT_FILE = TEMPLATE_DIR / "hr_subject.txt"
TEXT_BODY_FILE = TEMPLATE_DIR / "hr_email.txt"
HTML_BODY_FILE = TEMPLATE_DIR / "hr_email.html"

# Default attachment path (e.g., resume.pdf in project root)
RESUME_FILE = BASE_DIR / os.getenv("RESUME_PATH", "resume.pdf")

# Max emails to send in one daily run (to protect Gmail account health)
DAILY_LIMIT = int(os.getenv("DAILY_HR_LIMIT", "25"))
SCHEDULED_TIME = os.getenv("SCHEDULED_TIME", "09:30")


def load_templates():
    """Load subject, plain text body, and html body templates."""
    subject = "Application: Full Stack Developer / SDE-1 - {company}"
    text_body = "Hi {name},\n\nI am interested in opportunities at {company}.\n\nBest regards,"
    html_body = None

    if SUBJECT_FILE.exists():
        with open(SUBJECT_FILE, "r", encoding="utf-8") as f:
            subject = f.read().strip()

    if TEXT_BODY_FILE.exists():
        with open(TEXT_BODY_FILE, "r", encoding="utf-8") as f:
            text_body = f.read().strip()

    if HTML_BODY_FILE.exists():
        with open(HTML_BODY_FILE, "r", encoding="utf-8") as f:
            html_body = f.read().strip()

    return subject, text_body, html_body


def load_contacts():
    """Load all contacts from CSV file."""
    if not CONTACTS_CSV.exists():
        print(f"[ERROR] Contacts file not found at: {CONTACTS_CSV}")
        return []

    contacts = []
    with open(CONTACTS_CSV, "r", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        for row in reader:
            cleaned = {k.strip(): (v.strip() if v else "") for k, v in row.items() if k}
            if cleaned.get("email"):
                contacts.append(cleaned)
    return contacts


def save_contacts(contacts):
    """Save contacts back to CSV with updated statuses."""
    if not contacts:
        return

    fieldnames = ["email", "name", "company", "status", "sent_at"]
    # Include any extra custom headers if present
    for c in contacts:
        for key in c.keys():
            if key not in fieldnames:
                fieldnames.append(key)

    with open(CONTACTS_CSV, "w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(contacts)


def create_message(sender_email, recipient, subject_tpl, text_tpl, html_tpl):
    """Compose the email with subject, text/html body, and optional resume attachment."""
    name = recipient.get("name") or "Hiring Team"
    company = recipient.get("company") or "your company"
    to_email = recipient["email"]

    replacements = {
        "name": name,
        "company": company,
        "sender_email": sender_email,
        "email": to_email,
    }

    # Render subject and bodies with recipient values
    formatted_subject = subject_tpl.format(**replacements)
    formatted_text = text_tpl.format(**replacements)
    formatted_html = html_tpl.format(**replacements) if html_tpl else None

    # Mixed container to allow alternative bodies + attachments
    msg = MIMEMultipart("mixed")
    msg["Subject"] = formatted_subject
    msg["From"] = sender_email
    msg["To"] = to_email

    # Alternative container for plain text and HTML versions
    alt_part = MIMEMultipart("alternative")
    alt_part.attach(MIMEText(formatted_text, "plain", "utf-8"))
    if formatted_html:
        alt_part.attach(MIMEText(formatted_html, "html", "utf-8"))
    msg.attach(alt_part)

    # Attach resume if file exists
    if RESUME_FILE.exists():
        with open(RESUME_FILE, "rb") as f:
            attach = MIMEApplication(f.read(), _subtype="pdf")
            attach.add_header(
                "Content-Disposition",
                "attachment",
                filename=RESUME_FILE.name,
            )
            msg.attach(attach)

    return msg, formatted_subject


def send_daily_hr_batch(dry_run=False, limit=DAILY_LIMIT):
    """
    Finds pending HR contacts and sends personalized emails up to the batch limit.
    """
    sender_email = os.getenv("SENDER_EMAIL")
    sender_password = os.getenv("SENDER_PASSWORD")

    print("\n" + "=" * 60)
    print(f"📧 HR Outreach Mailer Cycle started at {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("=" * 60)

    if not sender_email or not sender_password or sender_email == "your_email@gmail.com":
        print("[ERROR] SENDER_EMAIL or SENDER_PASSWORD not configured in .env file.")
        return

    subject_tpl, text_tpl, html_tpl = load_templates()
    contacts = load_contacts()

    if not contacts:
        print(f"[INFO] No contacts found in {CONTACTS_CSV.name}.")
        return

    # Filter contacts with 'pending' status or blank status
    pending = [
        c for c in contacts
        if c.get("status", "").lower() in ["pending", ""]
    ]

    print(f"[Status] Total contacts: {len(contacts)} | Pending to send: {len(pending)}")

    if not pending:
        print("🎉 All HR contacts have already been emailed! Nothing pending.")
        return

    # Take up to the daily batch limit
    batch = pending[:limit]
    print(f"[Batch] Preparing to process {len(batch)} email(s) today (limit: {limit})...\n")

    if RESUME_FILE.exists():
        print(f"📎 Resume attachment detected: {RESUME_FILE.name}")
    else:
        print(f"⚠️  Note: Resume file not found at {RESUME_FILE.name} (sending without attachment).")

    if dry_run:
        print("\n🔍 [DRY RUN MODE] No real emails will be sent.")
        for idx, hr in enumerate(batch, 1):
            msg, subj = create_message(sender_email, hr, subject_tpl, text_tpl, html_tpl)
            print("-" * 50)
            print(f"Email {idx}/{len(batch)} Preview:")
            print(f"  To:      {hr['email']} ({hr.get('name', 'N/A')} @ {hr.get('company', 'N/A')})")
            print(f"  Subject: {subj}")
            print(f"  Status:  Pending -> [Would be marked as sent]")
        print("\n✅ Dry run complete. Everything looks ready.")
        return

    # Real sending mode: connect to SMTP
    try:
        print(f"Connecting to SMTP server (smtp.gmail.com:587)...")
        server = smtplib.SMTP("smtp.gmail.com", 587)
        server.starttls()
        server.login(sender_email, sender_password)
        print("✅ Successfully authenticated with Gmail SMTP server.\n")
    except Exception as e:
        print(f"[ERROR] Failed to connect / authenticate to SMTP server: {e}")
        return

    sent_count = 0
    try:
        for idx, hr in enumerate(batch, 1):
            to_email = hr["email"]
            name = hr.get("name") or "Hiring Team"
            company = hr.get("company") or "Company"

            print(f"[{idx}/{len(batch)}] Sending to {to_email} ({name} @ {company})...", end=" ", flush=True)

            try:
                msg, subj = create_message(sender_email, hr, subject_tpl, text_tpl, html_tpl)
                server.sendmail(sender_email, to_email, msg.as_string())

                # Update contact status
                hr["status"] = "sent"
                hr["sent_at"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                sent_count += 1
                print("SUCCESS ✅")

                # Save after each email to preserve state if interrupted
                save_contacts(contacts)

                # Delay 3 seconds between emails to respect Gmail rate limits
                if idx < len(batch):
                    time.sleep(3)

            except Exception as send_err:
                print(f"FAILED ❌: {send_err}")
                hr["status"] = f"error: {str(send_err)[:40]}"
                save_contacts(contacts)

    finally:
        server.quit()
        print(f"\n✨ Batch complete: {sent_count} of {len(batch)} email(s) successfully delivered.")
        print(f"Updated status saved to {CONTACTS_CSV.name}.\n")


def send_single_email(to_email, name="", company=""):
    """Send an immediate single email to any recipient and update CSV if present."""
    sender_email = os.getenv("SENDER_EMAIL")
    sender_password = os.getenv("SENDER_PASSWORD")

    if not sender_email or not sender_password or sender_email == "your_email@gmail.com":
        print("[ERROR] SENDER_EMAIL or SENDER_PASSWORD not configured in .env file.")
        return False

    to_email = to_email.strip()
    if not to_email:
        print("[ERROR] Recipient email is required.")
        return False

    subject_tpl, text_tpl, html_tpl = load_templates()
    contacts = load_contacts()

    # Check if recipient already exists in contacts CSV
    matched = next((c for c in contacts if c.get("email", "").lower() == to_email.lower()), None)
    recipient = matched if matched else {
        "email": to_email,
        "name": name.strip(),
        "company": company.strip(),
    }
    if matched:
        if name.strip():
            recipient["name"] = name.strip()
        if company.strip():
            recipient["company"] = company.strip()

    try:
        server = smtplib.SMTP("smtp.gmail.com", 587)
        server.starttls()
        server.login(sender_email, sender_password)
        msg, subj = create_message(sender_email, recipient, subject_tpl, text_tpl, html_tpl)
        server.sendmail(sender_email, to_email, msg.as_string())
        server.quit()
        print(f"✅ Single email sent to {to_email} (Subject: {subj})")

        if matched:
            matched["status"] = "sent"
            matched["sent_at"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            save_contacts(contacts)
            print(f"Updated status for {to_email} in {CONTACTS_CSV.name}.")
        return True
    except Exception as e:
        print(f"[ERROR] Failed to send email to {to_email}: {e}")
        if matched:
            matched["status"] = f"error: {str(e)[:40]}"
            save_contacts(contacts)
        return False


def start_scheduler(target_time=SCHEDULED_TIME):
    """Runs a daily schedule loop at target_time (e.g. '09:30')."""
    import schedule

    print("==================================================")
    print("         HR Outreach Daily Automation             ")
    print(f"   Scheduled to send every day at: {target_time} AM  ")
    print("   Press Ctrl + C to stop the scheduler           ")
    print("==================================================")

    # Schedule the job
    schedule.every().day.at(target_time).do(send_daily_hr_batch)

    print(f"Scheduler active. Waiting for {target_time}...")
    while True:
        schedule.run_pending()
        time.sleep(30)


if __name__ == "__main__":
    args = sys.argv[1:]

    if "--dry-run" in args:
        send_daily_hr_batch(dry_run=True)
    elif "--send-now" in args:
        send_daily_hr_batch(dry_run=False)
    elif "--send-one" in args:
        def _get_arg(flag, env_key):
            if flag in args:
                idx = args.index(flag)
                if idx + 1 < len(args):
                    return args[idx + 1]
            return os.getenv(env_key, "")

        target_email = _get_arg("--email", "TARGET_EMAIL")
        target_name = _get_arg("--name", "TARGET_NAME")
        target_company = _get_arg("--company", "TARGET_COMPANY")
        ok = send_single_email(target_email, target_name, target_company)
        sys.exit(0 if ok else 1)
    elif "--schedule" in args:
        start_scheduler(SCHEDULED_TIME)
    else:
        print("Usage:")
        print("  python hr_mailer.py --dry-run   : Preview emails without sending")
        print("  python hr_mailer.py --send-now  : Send batch immediately")
        print("  python hr_mailer.py --send-one --email a@b.com [--name N] [--company C]")
        print("  python hr_mailer.py --schedule  : Run scheduler every day at 09:30 AM")
