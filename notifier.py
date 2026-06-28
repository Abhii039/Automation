import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
import os
from dotenv import load_dotenv

load_dotenv()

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
    msg['Subject'] = f"Job Automation: Found {len(matched_jobs)} new jobs!"
    msg['From'] = sender_email
    msg['To'] = receiver_email

    html_content = "<h2>Here are your top job matches:</h2><ul style='list-style-type: none; padding: 0;'>"
    
    for job, analysis in matched_jobs:
        html_content += f"<li style='margin-bottom: 20px; padding: 15px; border: 1px solid #ccc; border-radius: 5px;'>"
        html_content += f"<h3>{job['title']} at {job['company']} ({job['location']})</h3>"
        html_content += f"<p><a href='{job['link']}' style='background-color: #007bff; color: white; padding: 10px 15px; text-decoration: none; border-radius: 3px;'>Apply Here</a></p>"
        html_content += f"<h4>AI Analysis:</h4>"
        html_content += f"<p>{analysis.replace(chr(10), '<br>')}</p>"
        html_content += f"</li>"
        
    html_content += "</ul>"
    
    part = MIMEText(html_content, 'html')
    msg.attach(part)

    try:
        server = smtplib.SMTP('smtp.gmail.com', 587)
        server.starttls()
        server.login(sender_email, sender_password)
        server.sendmail(sender_email, receiver_email, msg.as_string())
        server.quit()
        print("Email sent successfully!")
    except Exception as e:
        print(f"Failed to send email: {e}")
