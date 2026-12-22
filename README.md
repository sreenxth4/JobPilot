# JobPilot

First offline slice: score explicit job requirements against a structured candidate profile and produce a draft that references verified evidence. Sample data is synthetic. No AI rewriting, portal connection, email, or submission is implemented.

Run `python jobpilot.py examples/job.json examples/profile.json` and `python -m unittest discover -v`.

Next: multi-board job discovery, deeper eligibility rules, and supported portal adapters. Keep raw résumés, API keys, and application history outside Git.

Run `python serve.py` and open `http://127.0.0.1:8765` to try the Applications preview with a sample candidate. Use `Required: Python, FastAPI` on a line to check explicit requirements. General pasted descriptions only identify mentions of known profile skills; they do not establish actual eligibility.

Optionally select a candidate profile JSON with the same schema as `examples/profile.json`. A selected profile replaces the sample for that request only, is sent to the local server, and is not persisted. The Applications page ranks evidence and exports a job-specific plain-text résumé excerpt. It does not rewrite your résumé, certify eligibility, or submit applications. The Outreach page shows a copyable draft for the same posting when the title, company and evidence are present and no explicit required skill is missing. No contact discovery or email sending is implemented. Never commit a real profile or résumé.

Live discovery uses the public Greenhouse board API. Enter an employer board slug in the Applications page, or run `python discovery.py <board>`. Roles are shortlisted with title and India-location heuristics; the app does not verify eligibility, size the résumé match automatically, or submit applications. A selected listing is re-reviewed before an outreach draft can be exported.

Profiles may optionally contain a `resume` record with `name`, `contact`, `summary`, `education`, and `certifications`. Facts may specify a `kind` (`experience`, `projects`, or `other`) and a `group`. When a private profile includes a name, JobPilot can export a full plain-text résumé. It prioritizes sourced evidence for the posting, retains the other source facts and education, and does not generate unsupported text. See `examples/full-profile.json` for a synthetic example.

Selecting a live posting also enables an optional local application-form draft. JobPilot reads the employer's published questions, prefills only explicitly supplied basic contact fields, and leaves custom answers, file upload, legal consent, and demographics for review. It does not post candidate data to Greenhouse or submit applications.

The submission dry run lists missing fields or attachments, unchecked eligibility, and consent that still needs review. Even a clear dry run never sends an application; its success state means ready for manual submission only.

## Original-project integration

Install `python -m pip install -r requirements-integrations.txt` to enable the optional integration preview. In Applications, expand **AI CRM + OutreachFlow integration preview**. The posted job and résumé evidence pass through a job-specific adaptation of [AI-CRM](https://github.com/sreenxth4/AI-CRM)'s LangGraph StateGraph pattern. `integrations/crm_groq.py` carries forward its original client wrapper; preview does not invoke Groq or send profile data to an LLM. The [OutreachFlow](https://github.com/sreenxth4/OutreachFlow) Prospeo company-search request and Brevo email shape are adapted for a recruiter workflow. Preview prepares payloads only: no paid lookup, recipient enrichment, application submission, or email sending. The original healthcare database, tracked environment file, and sales email template were not imported.

With `PROSPEO_API_KEY` set privately in the local server environment, a reviewed application can optionally search one employer for recruiting contacts. The explicit lookup option may consume provider credits. By default no API is called. Results are not written to disk, and the Brevo preview has no send route.

### Application tracker

Save a live posting or run a local form dry run. JobPilot stores the posting ID, title, link and status in an ignored local SQLite database under `private/`; it does not store applicant answers, contact information, or résumés. Repeat saves update one requisition, and a recorded manual submission cannot be overwritten by later dry runs. Record a manual submission in Tracker only after you actually submit on the employer site. JobPilot does not send the application.

A full profile can also export a single-column Word résumé (`.docx`) alongside plain text. Export is local, uses the same source-grounded text, and does not upload it to an employer.

Optional AI wording suggestions use AI-CRM's original Groq client wrapper. They are disabled by default. If you set `GROQ_API_KEY` in your local server environment and explicitly opt in for a request, the service receives the posting and up to five matched source bullets (not profile contact fields). Results must refer to an existing source ID and cannot introduce numeric claims, but suggested wording still needs human review. Suggestions do not change the source profile, normal Word export, or application answers. Individually selected suggestions can be used in a separate reviewed Word export.

The interface groups discovery, résumé review, and employer questions under Applications, with separate Outreach and Tracker pages. **Load sample posting** fills a fictional job and clears any selected personal file or paid-provider switches. No action is sent to a third party unless the user explicitly selects a configured provider lookup or wording suggestion.

With Node available, run `node test_ui.cjs` for the UI smoke test in addition to the Python suite. It checks that the sample clears personal data and provider switches, the review stays in draft mode, and navigation switches among the three workspace views.

### Optional Brevo delivery

For a reviewed, selected posting, the Outreach page can preview one recipient, subject and body. Sandbox testing requires locally configured `BREVO_API_KEY` and `BREVO_SENDER_EMAIL` and uses Brevo's non-delivering sandbox header. Live sending is off unless the local operator explicitly sets `JOBPILOT_LIVE_OUTREACH=1`; that path requires another confirmation of the exact preview and locks repeat attempts for a posting and recipient. Never retry an uncertain attempt blindly. Provider acceptance does not confirm delivery. The source repo contains no credentials or sent messages.

### Daily workflow

Use Applications to scan up to five Greenhouse boards. Leave the list blank to use the starter board list. The optional refresh runs every 30 minutes only while this tab is open and visible. Tracked manual submissions are hidden from the shortlist. For a selected posting, JobPilot can export a local answer checklist and open the employer application. The public Greenhouse feed is read-only for JobPilot; live submission credentials belong to employers, so candidate-side submission stays on the employer site.

### Start the release locally

On Windows, double-click `Start-JobPilot.cmd`. On other systems run `python launch.py`. Both open a loopback-only web page. Optional integrations use the install instructions above. Do not put keys in this repository. To reuse the tracker from a previous checkout, set the local `JOBPILOT_TRACKER_DB` environment variable to that database path before launching.

### AI CRM browser widget (Chrome or Edge, Greenhouse preview)

1. In Chrome or Edge, open the browser’s Extensions page, turn on Developer mode, then choose **Load unpacked** and select this repository’s `browser-assist` folder.
2. Open a supported Greenhouse posting. Click **JobPilot AI CRM** in the browser toolbar and **Enable widget on this site**. The optional permission is limited to that Greenhouse hostname, not all sites. The bottom-right widget reappears on new job tabs at an enabled hostname.
3. In the toolbar, choose **Import your private JobPilot profile JSON**, review the populated contact fields, and click **Save approved details**. Imports read only supported contact fields from a JobPilot profile, not employment details or other résumé evidence. Missing and conflicting contacts are not guessed. You can also enter details directly. Alternatively, import and approve a JobPilot form-fill JSON for one exact posting. Details stay in browser-session memory; clear them from the toolbar or close the browser. Keep downloaded form-fill files private.
4. On the actual employer page, click the bottom-right **JobPilot AI CRM** button and choose **Fill this application**, or type that command and press Enter. It checks the current posting and form, fills only approved blank contact/profile fields, and checks that the values stayed in place. It flags other required fields and does not mark the application ready to submit.

This preview does not guess custom answers, overwrite existing entries, attach files, consent, solve verification challenges, or submit. When a portal has a separate phone-country selector, select the country and enter the phone yourself. The job description and form are checked on the open tab; they are not sent to an AI service by this extension. End users choose which sites to enable. Cognizant, Accenture and Infosys are future compatibility targets, not supported sites.

Run schema/permissions tests with `node test_form_assist.cjs`. The DOM and session-routing tests run with `npm install --no-save jsdom@26` and `node test_form_assist_dom.cjs`. A Chromium fixture for navigation, fill, readback and no-submit checks is available with `python test_form_assist_browser.py` (requires Playwright and a Chromium executable). Fixtures use synthetic values and intercept all page requests; never use personal data for regression tests.

### Private tracker migration

Export posting metadata from the existing local tracker (replace the paths with
your own):

```powershell
python export_tracker.py --db "C:\path\to\tracker.sqlite3" --out "C:\path\to\tracker-export.json"
```

The original database is opened read-only, and the export includes every valid
Greenhouse posting, not just the 200 displayed in the tracker. It excludes
candidate answers and original URLs (which can contain personal tracking
tokens). Keep the JSON private. In the owner-only hosted app, open Tracker,
choose **Import a private Windows tracker export**, preview counts and conflicts,
and confirm the reviewed import. Existing submitted entries cannot be downgraded.
Conflicting states are retained for review, and repeating the same import does
not create duplicates. The local database remains unchanged.

Discovery now hides all confirmed submitted posting IDs before applying trainee
and result limits. It does not infer eligibility from a title or submit an
application.

Optional AI wording suggestions are deliberately conservative. They keep
substantive source words and numeric values in order and permit limited
grammar or wording substitutions; they are not proof of factual equivalence.
Review the original and suggested bullet before selecting it for a separate
export. The original profile is not modified.
