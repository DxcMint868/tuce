"""Build a per-filing handoff from saved evidence without rewriting the investigation."""
from . import chinese
from .followup import UNITS, diagnose, reconcile


def brief(doc):
    saved = doc["analysis"]
    analysis = saved.copy()
    # Older runs can predate the scope check. Keep any new finding distinct.
    if saved["verdict"] == "Needs review":
        reconcile(dict(doc, analysis=analysis))
    rows = analysis["records"]
    delta = analysis["delta"]
    resolution = analysis.get("resolution")
    result = dict(title=analysis["verdict"], summary=analysis["finding"],
                  ask=analysis["followup"], resolution=resolution)
    if resolution:
        result.update(summary=resolution["summary"], focus=next(
            (i for i, r in enumerate(rows)
             if r["stage"] == "requested" and r["page"] == resolution["page"]), 0))
    elif delta is not None:
        prior = next(r for r in rows if r["stage"] == "approved")
        revision = next(r for r in rows if r["stage"] in ("requested", "planned"))
        before, after = prior["annual"], revision["annual"]
        unit = UNITS[prior["basis"]]
        stage = revision["stage"].capitalize()
        percent = f"{delta / before:+.1%}" if before and delta else ""
        if percent in ("+0.0%", "-0.0%"):
            percent = "less than 0.1%"
        if delta:
            direction = "higher" if delta > 0 else "lower"
            change = f"{abs(delta):,} {unit} {direction}"
            title = f"{stage} capacity is {direction}"
            summary = f"The {revision['stage']} annual capacity is {change} than the prior approval."
        else:
            title = "No change in capacity"
            summary = f"Both figures are {after:,} {unit} per year."
        result.update(title=title, summary=summary, percent=percent, unit=unit,
                      revised=after, stage=revision["stage"],
                      ask=("Ask for the issued permit, commissioning date and monthly production logs."
                           if delta > 0 else
                           "Ask for the latest approved schedule and monthly production by workshop."))
    elif not rows:
        result.update(summary="No annual figure could be matched to the selected pages.",
                      ask="Request the product schedule with annual units and the approval date.")
    else:
        gap = diagnose(analysis)
        guidance = {
            "conflicting figures": ("The filing lists several scopes or phases. A single change would be misleading.",
                                    "Ask which approval covers the entire site and request its product schedule."),
            "missing prior approval": ("No prior approval was matched to this product.",
                                       "Request the earlier approved capacity schedule for the same site and product."),
            "missing revised capacity": ("No revised annual figure was matched to this product.",
                                         "Request the revised application and its annual capacity table."),
            "incompatible units": ("The approval and revision use different units.",
                                   "Request both schedules in the same annual unit."),
        }
        if gap in guidance:
            result["summary"], result["ask"] = guidance[gap]
    return result


def review(job):
    """Return a read-only view with a copyable note; keep documents independent."""
    notes = [f"{job['company']} / {job['product']} · Nghệ An, Vietnam",
             f"Investigation: {job['retrieved']}", "Capacity figures do not establish actual output."]
    documents = []
    for i, doc in enumerate(job["documents"], 1):
        info = brief(doc)
        zh = chinese.filing_text(doc, info)
        documents.append(dict(doc, brief=info, zh=zh, hant=chinese.traditional_filing(doc, zh)))
        notes.extend(["", f"Filing {i} · {doc['origin']} · {info['title']}", info["summary"]])
        if info.get("percent"):
            notes.append(f"Change from prior approval: {info['percent']}")
        if info["resolution"]:
            r = info["resolution"]
            if not doc["analysis"].get("resolution"):
                notes.append("Saved verdict: Needs review. Finding based on rechecking the saved pages.")
            notes.append(f"Scope note (p. {r['page']}): “{r['quote']}”")
        for r in doc["analysis"]["records"]:
            notes.append(f"{r['stage'].capitalize()}: {r['annual']:,} {UNITS[r['basis']]}/year "
                         f"(p. {r['page']}) · {r['label']}")
        notes.extend([info["ask"], doc["url"]])
    return dict(job, documents=documents, note="\n".join(notes), note_zh=chinese.findings(job, documents),
                note_hant=chinese.findings(job, documents, traditional=True))
