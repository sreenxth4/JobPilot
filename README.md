# JobPilot

First offline slice: score explicit job requirements against a structured candidate profile and produce a draft that references verified evidence. Sample data is synthetic. No AI rewriting, portal connection, email, or submission is implemented.

Run `python jobpilot.py examples/job.json examples/profile.json` and `python -m unittest discover -v`.

Next: richer eligibility rules, per-posting résumé drafts with source references, and a React application review page. Recruiter discovery and outreach remain a separate workflow sharing the same job ID. Keep raw résumés, API keys, and application history outside Git.
