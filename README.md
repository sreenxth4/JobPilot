# JobPilot

First offline slice: score explicit job requirements against a structured candidate profile and produce a draft that references verified evidence. Sample data is synthetic. No AI rewriting, portal connection, email, or submission is implemented.

Run `python jobpilot.py examples/job.json examples/profile.json` and `python -m unittest discover -v`.

Next: richer eligibility rules, per-posting résumé drafts with source references, and a React application review page. Recruiter discovery and outreach remain a separate workflow sharing the same job ID. Keep raw résumés, API keys, and application history outside Git.

Run `python serve.py` and open `http://127.0.0.1:8765` to try the Applications preview with a sample candidate. Use `Required: Python, FastAPI` on a line to check explicit requirements. General pasted descriptions only identify mentions of known profile skills; they do not establish actual eligibility.

Optionally select a candidate profile JSON with the same schema as `examples/profile.json`. A selected profile replaces the sample for that request only, is sent to the local server, and is not persisted. The page can download the selected evidence as plain-text résumé bullets; it does not rewrite them with AI. Never commit a real profile or résumé.
