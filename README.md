# JobPilot

First offline slice: score explicit job requirements against a structured candidate profile and produce a draft that references verified evidence. Sample data is synthetic. No AI rewriting, portal connection, email, or submission is implemented.

Run `python jobpilot.py examples/job.json examples/profile.json` and `python -m unittest discover -v`.

Next: live job discovery, deeper eligibility rules, full résumé document rendering, and supported portal adapters. Keep raw résumés, API keys, and application history outside Git.

Run `python serve.py` and open `http://127.0.0.1:8765` to try the Applications preview with a sample candidate. Use `Required: Python, FastAPI` on a line to check explicit requirements. General pasted descriptions only identify mentions of known profile skills; they do not establish actual eligibility.

Optionally select a candidate profile JSON with the same schema as `examples/profile.json`. A selected profile replaces the sample for that request only, is sent to the local server, and is not persisted. The Applications page ranks evidence and exports a job-specific plain-text résumé excerpt. It does not rewrite your résumé, certify eligibility, or submit applications. The Outreach page shows a copyable draft for the same posting when the title, company and evidence are present and no explicit required skill is missing. No contact discovery or email sending is implemented. Never commit a real profile or résumé.
