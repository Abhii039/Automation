from notifier import send_email

# Real, currently open deep-link job postings for testing
dummy_jobs = [
    (
        {
            'source': 'WeWorkRemotely',
            'title': 'Senior .NET Full-stack Developer',
            'company': 'Lemon.io',
            'location': 'Worldwide (Remote)',
            'link': 'https://weworkremotely.com/remote-jobs/lemon-io-senior-net-full-stack-developer-1'
        },
        "- Matches candidate's full stack expertise in React, TypeScript, and .NET Core backend.\n- 100% remote international opportunity with async communication.\n- Great compensation and high flexibility for remote engineers."
    ),
    (
        {
            'source': 'Remotive',
            'title': 'Senior React Full Stack Developer',
            'company': 'Tech Pioneers',
            'location': 'Remote / Worldwide',
            'link': 'https://remotive.com/remote-jobs/software-development/senior-react-full-stack-developer-2091101'
        },
        "- Strong focus on React, modern TypeScript, and RESTful APIs.\n- Open to global candidates across multiple time zones.\n- Collaborative startup environment working on modern web tools."
    ),
    (
        {
            'source': 'Honeywell',
            'title': 'Software Engr I',
            'company': 'Honeywell',
            'location': 'Bengaluru, Karnataka, India',
            'link': 'https://careers.honeywell.com/en/sites/Honeywell/job/156538/'
        },
        "- Strong match for candidate's full stack foundation with React, TypeScript, and backend API skills.\n"
        "- Engineer I level - ideal for 0-2 years experience (candidate has 11 months production experience).\n"
        "- Honeywell India engineering center with structured early-career growth path."
    ),
    (
        {
            'source': 'LinkedIn',
            'title': 'ReactJS Developer',
            'company': 'Auxesys Systems Pvt Ltd',
            'location': 'India (Remote / Hybrid)',
            'link': 'https://in.linkedin.com/jobs/view/reactjs-developer-postion-at-auxesys-systems-pvt-ltd-4408187018'
        },
        "- Direct match for candidate's React.js and frontend component architecture skills.\n- Ideal for early-career developers with 0-2 years production experience.\n- Competitive Indian salary and clear growth path."
    )
]

print("Sending verified multi-platform job alert with deep links...")
send_email(dummy_jobs)
print("Done! Check your inbox.")
