"""Gate a local-only application dry run. Never submits or stores a payload."""
def preflight(draft, reviewed=False):
    blockers = []
    if reviewed is not True:
        blockers.append("Full posting eligibility has not been reviewed.")
    for row in draft["fields"]:
        if row["required"] and row["status"] != "prefilled":
            blockers.append("Required " + ("attachment" if row["status"]=="attach_manually" else "answer")
                            + ": " + row["label"])
    if draft["manual_consent_review"]:
        blockers.append("Review the employer's consent choices on its application form.")
    if not draft["fields"]:
        blockers.append("The employer did not publish any application fields.")
    return {"mode":"dry_run","state":"blocked" if blockers else "ready_for_manual_submission",
            "blockers":blockers,"submitted":False}
