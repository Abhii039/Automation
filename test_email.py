from notifier import send_email

dummy_job = {
    'title': 'DEMO: React Frontend Developer',
    'company': 'Awesome Startup Inc.',
    'location': 'Ahmedabad, Gujarat, India',
    'link': 'https://linkedin.com'
}

analysis = "- This is a test email to verify your automation system is working properly.\n- Your App Password is correct and Gmail is successfully connected.\n- Great match for your React and ASP.NET skills."

print("Sending demo email...")
send_email([(dummy_job, analysis)])
print("Done!")
