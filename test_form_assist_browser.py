"""Live Chromium, synthetic routed employer form; never sends to Greenhouse.

Run separately: python test_form_assist_browser.py
Requires Python Playwright and Chromium (CHROMIUM=... to set the binary).
"""
import json
import os
from pathlib import Path
import shutil
import tempfile
from playwright.sync_api import sync_playwright

BASE = "https://job-boards.greenhouse.io/example/jobs/"
PROFILE = {"first_name":"Ada","last_name":"Example","email":"ada@example.test",
           "phone":"+919876543210","linkedin_url":"https://www.linkedin.com/in/example/",
           "github_url":"https://github.com/example"}


def fixture(path, second=False):
    return f'''<!DOCTYPE html><meta charset="utf-8"><main><h1>Fixture engineer</h1>
    <div class="job__description">Fixture requirements: Python and REST.</div>
    <form id="application-form" action="{path}">
      <label for="first_name">First Name*</label><input id="first_name" required>
      <label for="last_name">Last Name</label><input id="last_name" value="Preserve">
      <label for="email">Email*</label><input id="email" required type="email">
      {"<label for='country'>Country</label><select id='country' required><option value=''>Select</option><option>India +91</option></select>" if not second else ""}
      <label for="phone">Phone</label><input id="phone" type="tel" required>
      <label for="q1">LinkedIn Profile*</label><input id="q1" required>
      <label for="q2">Github Profile*</label><input id="q2" required>
      <label for="salary">Expected CTC</label><input type="number" id="salary" required>
      <label for="resume">Résumé</label><input type="file" id="resume" required>
      <label for="accept">Consent</label><input type="checkbox" id="accept" required>
      <button id="apply">Submit Application</button>
    </form><script>
    window.submitAttempts=0;
    document.querySelector('#application-form').addEventListener('submit', e=>{{e.preventDefault();window.submitAttempts++}});
    document.querySelector('#email').addEventListener('change',e=>setTimeout(()=>e.target.value='',25));
    document.querySelector('#q1').addEventListener('change',e=>setTimeout(()=>{{
      const replacement=e.target.cloneNode();replacement.value=e.target.value;e.target.replaceWith(replacement);
    }},30));
    document.querySelector('#q2').addEventListener('change',e=>setTimeout(()=>{{
      const replacement=e.target.cloneNode();replacement.value='';e.target.replaceWith(replacement);
    }},35));
    </script></main>'''


def text_ax(page, context, expected):
    cdp = context.new_cdp_session(page)
    try:
        return any(expected in item.get("name", {}).get("value", "")
                   for item in cdp.send("Accessibility.getFullAXTree")["nodes"])
    finally:
        cdp.detach()


def open_widget(page, context):
    assert text_ax(page, context, "JobPilot AI CRM"), "Widget missing"
    page.mouse.click(1050, 670)  # fixed bottom-right button, with the test viewport below
    assert text_ax(page, context, "Fill this application"), "Widget did not open"


def run():
    root = Path(__file__).resolve().parent
    executable = os.environ.get("CHROMIUM") or shutil.which("chromium") or shutil.which("google-chrome")
    assert executable, "Set CHROMIUM to your Chromium binary"
    with tempfile.TemporaryDirectory() as td, sync_playwright() as p:
        temp = Path(td)
        folder = temp / "extension"
        shutil.copytree(root / "browser-assist", folder)
        # Pre-grant only the test origin on this temporary copy. Chromium's native permission
        # confirmation dialog is outside the headless page. Production declares optional access.
        m = json.loads((folder / "manifest.json").read_text())
        m["host_permissions"] = [m["optional_host_permissions"][0]]
        (folder / "manifest.json").write_text(json.dumps(m))
        context = p.chromium.launch_persistent_context(str(temp / "profile"), executable_path=executable,
            headless=True, chromium_sandbox=True, ignore_default_args=['--disable-extensions'], viewport={"width":1120,"height":710}, args=[
            f"--disable-extensions-except={folder}",f"--load-extension={folder}"])
        try:
            def handle(route):
                url = route.request.url
                path = "/example/jobs/43" if url.endswith("/43") else "/example/jobs/42"
                if url == "https://listing.example/start":
                    route.fulfill(status=302, headers={"location":BASE+"43"})
                elif url.startswith(BASE):
                    route.fulfill(body=fixture(path, path.endswith("43")),content_type="text/html")
                else:
                    route.fulfill(body="<html><body>Unrelated tab</body></html>",content_type="text/html")
            context.route("**/*",handle)
            worker = context.service_workers[0] if context.service_workers else context.wait_for_event("serviceworker",timeout=15000)
            ext = worker.url.split("/")[2]
            setup=context.new_page()
            setup.goto(f"chrome-extension://{ext}/popup.html")
            for k,v in PROFILE.items():setup.locator(f"[name={k}]").fill(v)
            setup.get_by_role("button",name="Save approved details").click()
            setup.get_by_text("Saved for this session. Close this panel to use the widget.").wait_for()
            # Production popup registration function is exercised with the browser already on a supported URL.
            page=context.new_page()
            page.goto(BASE+"42")
            # Register the same content scripts and matches in Chromium; the headless popup is a tab,
            # unlike the toolbar which does not replace the active job tab.
            worker.evaluate("""async () => chrome.scripting.registerContentScripts([{
              id:'jobpilot-job-boards',matches:['https://job-boards.greenhouse.io/*/jobs/*'],
              js:['form.js','widget.js'],allFrames:false,persistAcrossSessions:true,runAt:'document_idle'
            }])""")
            page.reload()
            page.wait_for_timeout(300)
            open_widget(page,context)
            assert page.locator("#first_name").input_value()==""
            page.keyboard.type("Fill this application")
            page.keyboard.press("Enter")
            page.wait_for_timeout(550)
            assert page.locator("#first_name").input_value()=="Ada"
            assert page.locator("#last_name").input_value()=="Preserve"
            assert page.locator("#email").input_value()==""
            assert page.locator("#q1").input_value()==PROFILE["linkedin_url"]
            assert page.locator("#q2").input_value()==""
            assert page.locator("#phone").input_value()==""
            assert page.locator("#country").input_value()==""
            assert text_ax(page,context,"2 fields confirmed")
            assert text_ax(page,context,"Email: The form didn’t retain")
            assert text_ax(page,context,"GitHub profile: The form didn’t retain")
            assert text_ax(page,context,"Select country and enter phone manually")
            assert text_ax(page,context,"Expected CTC: review")
            assert page.locator("#salary").input_value()==""
            assert not page.locator("#accept").is_checked()
            assert page.evaluate("submitAttempts")==0
            # A changed JD requires a new explicit command via a reopened widget.
            page.reload()
            page.wait_for_timeout(250)
            open_widget(page,context)
            page.locator(".job__description").evaluate("(e) => { e.textContent='Replacement job description'; }")
            page.keyboard.press("Enter")
            page.wait_for_timeout(350)
            assert page.locator("#first_name").input_value()==""
            assert text_ax(page,context,"posting or form changed")
            # A saved exact-post packet cannot transfer values to another job.
            worker.evaluate("""({url}) => chrome.storage.session.set({crmJobPacket:{
                destination:{board:'example',id:'42'},answers:{first_name:'Only Forty Two'}}})""",{"url":BASE+"42"})
            new=context.new_page()
            new.goto("https://listing.example/start")
            new.wait_for_url(BASE+"43")
            new.wait_for_timeout(300)
            open_widget(new,context)
            assert new.locator("#first_name").input_value()==""
            new.keyboard.press("Enter")
            new.wait_for_timeout(550)
            assert new.locator("#first_name").input_value()=="Ada"
            assert new.locator("#phone").input_value()==PROFILE["phone"]
            assert new.evaluate("submitAttempts")==0
            outside=context.new_page()
            outside.goto("https://unrelated.example/")
            assert not text_ax(outside,context,"JobPilot AI CRM")
            unlisted=context.new_page()
            unlisted.goto("https://job-boards.greenhouse.io/example")
            assert not text_ax(unlisted,context,"JobPilot AI CRM")
            print("Chromium widget passed: click/command, redirect/new tab, scoped profile, retained values, and no submit.")
        finally:
            context.close()

if __name__ == "__main__":
    run()
