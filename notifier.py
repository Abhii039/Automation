import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
import os
from dotenv import load_dotenv

load_dotenv()

SOURCE_COLORS = {
    "LinkedIn": "#0A66C2",
    "WeWorkRemotely": "#E65100",
    "Wellfound": "#111827",
    "Remotive": "#059669",
    "Jobicy": "#4F46E5",
    "Arbeitnow": "#0284C7",
    # Company career websites
    "Honeywell": "#FF3D00",
    "NeoSOFT": "#6D28D9",
    "Stripe": "#635BFF",
    "Databricks": "#FF3621",
    "MongoDB": "#4DB33D",
    "GitLab": "#FC6D26",
    "Elastic": "#FEC514",
    "Cloudflare": "#F6821F",
}

def send_email(matched_jobs):
    if not matched_jobs:
        print("No matching jobs to send.")
        return

    sender_email = os.getenv("SENDER_EMAIL")
    sender_password = os.getenv("SENDER_PASSWORD")
    receiver_email = os.getenv("RECEIVER_EMAIL")

    if not sender_email or sender_email == "your_email@gmail.com":
        print("Email credentials not configured in .env. Skipping email notification.")
        return

    msg = MIMEMultipart("alternative")
    msg['Subject'] = f"🚀 Job Match Alert: {len(matched_jobs)} New SDE-1 / Full Stack & Remote Developer Roles Found!"
    msg['From'] = f"Job Hunter AI <{sender_email}>"
    msg['To'] = receiver_email

    cards_html = ""
    for job, analysis in matched_jobs:
        source = job.get('source', 'Web')
        badge_color = SOURCE_COLORS.get(source, "#4B5563")
        location = job.get('location', 'Remote')
        company = job.get('company', 'Company')
        title = job.get('title', 'Software Developer')
        link = job.get('link', '#')

        analysis_formatted = analysis.replace('\n', '<br>').replace('*', '&bull;')

        cards_html += f"""
        <div style="margin-bottom: 24px; padding: 20px; background-color: #ffffff; border: 1px solid #e5e7eb; border-radius: 8px; box-shadow: 0 1px 3px rgba(0,0,0,0.08);">
            <div style="margin-bottom: 10px;">
                <span style="background-color: {badge_color}; color: #ffffff; padding: 4px 10px; font-size: 11px; font-weight: bold; border-radius: 12px; text-transform: uppercase; letter-spacing: 0.5px;">
                    {source}
                </span>
                <span style="background-color: #f3f4f6; color: #4b5563; padding: 4px 10px; font-size: 11px; font-weight: 600; border-radius: 12px; margin-left: 6px;">
                    📍 {location}
                </span>
            </div>
            <h3 style="margin: 6px 0 4px 0; color: #111827; font-size: 18px; font-weight: 700;">
                {title}
            </h3>
            <p style="margin: 0 0 12px 0; color: #6b7280; font-size: 14px; font-weight: 500;">
                🏢 {company}
            </p>
            <div style="background-color: #f9fafb; padding: 12px 16px; border-left: 4px solid #3b82f6; border-radius: 4px; margin-bottom: 14px;">
                <strong style="color: #1f2937; font-size: 13px; text-transform: uppercase; letter-spacing: 0.5px;">💡 AI Recruiter Match Analysis:</strong>
                <div style="margin-top: 6px; color: #374151; font-size: 13px; line-height: 1.6;">
                    {analysis_formatted}
                </div>
            </div>
            <div>
                <a href="{link}" target="_blank" style="display: inline-block; background-color: #2563eb; color: #ffffff; font-weight: 600; font-size: 14px; text-decoration: none; padding: 10px 20px; border-radius: 6px;">
                    View & Apply Now &rarr;
                </a>
            </div>
        </div>
        """

    html_content = f"""
    <!DOCTYPE html>
    <html>
    <head>
        <meta charset="utf-8">
    </head>
    <body style="margin: 0; padding: 24px; font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Helvetica, Arial, sans-serif; background-color: #f3f4f6;">
        <div style="max-width: 680px; margin: 0 auto;">
            <div style="background: linear-gradient(135deg, #1e3a8a 0%, #3b82f6 100%); color: white; padding: 24px; border-radius: 8px 8px 0 0; text-align: center;">
                <h1 style="margin: 0; font-size: 24px; font-weight: 800; letter-spacing: -0.5px;">🎯 Full Stack Developer Matches</h1>
                <p style="margin: 8px 0 0 0; font-size: 14px; opacity: 0.9;">
                    React &bull; ASP.NET Core &bull; TypeScript &bull; SQL &bull; Remote & International
                </p>
                <div style="margin-top: 12px; display: inline-block; background: rgba(255,255,255,0.2); padding: 4px 12px; border-radius: 12px; font-size: 12px;">
                    Found <strong>{len(matched_jobs)}</strong> top matching opportunities
                </div>
            </div>
            <div style="background-color: #f9fafb; padding: 20px; border-radius: 0 0 8px 8px;">
                {cards_html}
            </div>
            <div style="text-align: center; margin-top: 20px; color: #9ca3af; font-size: 12px;">
                Job Automation Engine &bull; Company Career Sites (Honeywell, NeoSOFT, Stripe, Databricks, MongoDB, GitLab, Elastic, Cloudflare) &bull; LinkedIn, WeWorkRemotely, Wellfound, Remotive, Jobicy &amp; Arbeitnow
            </div>
        </div>
    </body>
    </html>
    """

    part = MIMEText(html_content, 'html')
    msg.attach(part)

    try:
        server = smtplib.SMTP('smtp.gmail.com', 587)
        server.starttls()
        server.login(sender_email, sender_password)
        server.sendmail(sender_email, receiver_email, msg.as_string())
        server.quit()
        print(f"Email sent successfully with {len(matched_jobs)} job matches!")
    except Exception as e:
        print(f"Failed to send email: {e}")
