from django.shortcuts import render, redirect
from django.utils import timezone
from django.views.decorators.http import require_http_methods

from .models import SimulationToken
from . import services


# Safe landing-page templates are inline HTML strings for now — Phase 6
# replaces these with a proper templated design system.

LANDING_PAGE_TEMPLATE = """
<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <title>PhishGuard Awareness — Simulation Feedback</title>
  <style>
    body { font-family: system-ui, -apple-system, "Segoe UI", Roboto, sans-serif;
           background: #0b1220; color: #e8eef7; margin: 0; padding: 2rem; }
    .card { max-width: 720px; margin: 3rem auto; background: #101b33;
            border: 1px solid #1e2a45; border-radius: 12px; padding: 2rem; }
    h1 { font-size: 1.5rem; margin-top: 0; color: #7cc4ff; }
    h2 { font-size: 1.15rem; margin-top: 1.5rem; color: #9ad7ff; }
    p, li { line-height: 1.55; }
    ul { padding-left: 1.25rem; }
    .badge { display: inline-block; background: #16324f; color: #9ad7ff;
             padding: 0.25rem 0.5rem; border-radius: 999px; font-size: 0.75rem; }
    .cta { display: inline-block; margin-top: 1rem; background: #1f7ae0;
           color: white; padding: 0.5rem 1rem; border-radius: 8px;
           text-decoration: none; }
    .muted { color: #98a7bf; font-size: 0.875rem; }
    .alert { background: #3b1d1d; border: 1px solid #6a2a2a; color: #ffb4b4;
             padding: 0.75rem 1rem; border-radius: 8px; margin-bottom: 1rem; }
  </style>
</head>
<body>
  <div class="card">
    <span class="badge">AUTHORIZED SECURITY-AWARENESS SIMULATION</span>
    <h1>This was a controlled simulation</h1>

    {% if already_used %}
      <div class="alert">This simulation link has already been used once.
      For more context, review the explanation below.</div>
    {% elif expired %}
      <div class="alert">This simulation link has expired. No further action is needed.</div>
    {% endif %}

    <p>
      The message you clicked was part of a controlled phishing-awareness
      exercise run by <strong>{{ organization_name }}</strong>.
      <strong>No credentials were collected</strong>, no account was at risk,
      and no further action is required.
    </p>

    <h2>What warning signs were in the message?</h2>
    <ul>
      {% for sign in warning_signs %}<li>{{ sign }}</li>{% endfor %}
    </ul>

    <h2>What should you do differently next time?</h2>
    <ul>
      <li>Verify the sender's email address and domain — not just the display name.</li>
      <li>Hover over links before clicking, and inspect the real destination URL.</li>
      <li>Treat urgent "verify now" or "action required" language as a red flag.</li>
      <li>When in doubt, use your organization's reporting workflow instead of clicking.</li>
    </ul>

    <h2>Report suspicious emails</h2>
    <p class="muted">
      Use your organization's suspicious-email reporting channel (PhishGuard
      SME's reporting workflow or your internal reporting mailbox).
    </p>
  </div>
</body>
</html>
"""


SAFE_CREDENTIAL_PROMPT_TEMPLATE = """
<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <title>PhishGuard Awareness — Safe Credential Prompt Demo</title>
  <style>
    body { font-family: system-ui, -apple-system, "Segoe UI", Roboto, sans-serif;
           background: #0b1220; color: #e8eef7; margin: 0; padding: 2rem; }
    .card { max-width: 560px; margin: 3rem auto; background: #101b33;
            border: 1px solid #1e2a45; border-radius: 12px; padding: 2rem; }
    h1 { font-size: 1.3rem; margin-top: 0; color: #7cc4ff; }
    p { line-height: 1.55; }
    .fake-form { background: #0d1628; border: 1px dashed #2a3a5a;
                 padding: 1rem; border-radius: 8px; margin-top: 1rem; }
    .fake-form label { display: block; margin: 0.5rem 0 0.25rem; font-size: 0.85rem; }
    .fake-form input { width: 100%; padding: 0.4rem; border-radius: 6px;
                       border: 1px solid #23304a; background: #0a1224; color: #dde6f5; }
    .fake-form button { margin-top: 1rem; background: #1f7ae0; color: white;
                        padding: 0.5rem 1rem; border-radius: 8px; border: none;
                        cursor: pointer; }
    .note { color: #98a7bf; font-size: 0.85rem; margin-top: 1rem; }
    .big-alert { background: #3b1d1d; border: 1px solid #6a2a2a; color: #ffb4b4;
                 padding: 0.75rem 1rem; border-radius: 8px; margin-bottom: 1rem; }
  </style>
</head>
<body>
  <div class="card">
    <div class="big-alert">
      <strong>SAFE DEMONSTRATION ONLY.</strong>
      This page <em>never</em> captures or transmits anything you type.
    </div>
    <h1>This looks like a login page — but it isn't real</h1>
    <p>
      In a real phishing attack, you would now be typing your password into an
      attacker-controlled page. In this simulation, <strong>no credentials are
      collected, stored, or sent anywhere</strong>.
    </p>

    <div class="fake-form">
      <label for="fake-email">Email</label>
      <input id="fake-email" type="text" value="demo@example.test" disabled />
      <label for="fake-password">Password (demonstration only — never submitted)</label>
      <input id="fake-password" type="password" placeholder="Nothing is captured" disabled />
      <button type="button" onclick="window.location='{{ complete_url }}'">
        I understand — show me the debrief
      </button>
    </div>

    <p class="note">
      The button above is the safe interaction. It records only that you clicked
      it — nothing you type is ever captured.
    </p>
  </div>
</body>
</html>
"""


def _lookup(raw_token: str):
    h = SimulationToken.hash_token(raw_token)
    return SimulationToken.objects.select_related(
        "campaign", "campaign__template", "campaign__organization", "employee"
    ).filter(token_hash=h).first()


@require_http_methods(["GET"])
def landing(request, token: str):
    """
    Public landing page — reachable without authentication, protected by the
    signed token. Records a `landing_visit` event when the token is usable.
    """
    obj = _lookup(token)
    if obj is None:
        return render(request, "simulation/_invalid.html", status=404) if False else _invalid_page()

    expired = obj.expires_at <= timezone.now()
    already_used = obj.consumed_at is not None

    # Only record a landing_visit when the token is still usable
    if obj.is_usable():
        services.record_interaction(token=obj, event_type="landing_visit")
        # Also record a link_click the first time we see the landing page,
        # since the landing URL is reached by clicking the email link.
        # (Estimated opens are recorded separately by the pixel endpoint.)
        services.consume_token(obj)

    warning_signs = [
        s.strip() for s in (obj.campaign.template.expected_warning_signs or "").splitlines()
        if s.strip()
    ] or ["Generic greeting", "Urgent or threatening language", "Unexpected link"]

    html = LANDING_PAGE_TEMPLATE
    html = html.replace("{{ organization_name }}", obj.campaign.organization.name)
    # Render the list of warning signs and the two status flags via simple replacement
    items = "".join(f"<li>{s}</li>" for s in warning_signs)
    html = html.replace(
        "{% for sign in warning_signs %}<li>{{ sign }}</li>{% endfor %}",
        items,
    )
    # Status banner
    banner = ""
    if already_used:
        banner = (
            '<div class="alert">This simulation link has already been used once. '
            'For more context, review the explanation below.</div>'
        )
    elif expired:
        banner = (
            '<div class="alert">This simulation link has expired. '
            'No further action is needed.</div>'
        )
    html = html.replace(
        "{% if already_used %}\n      <div class=\"alert\">This simulation link has already been used once.\n      For more context, review the explanation below.</div>\n    {% elif expired %}\n      <div class=\"alert\">This simulation link has expired. No further action is needed.</div>\n    {% endif %}",
        banner,
    )
    from django.http import HttpResponse
    return HttpResponse(html, content_type="text/html; charset=utf-8")


@require_http_methods(["GET"])
def credential_prompt(request, token: str):
    """
    OPTIONAL safe credential-prompt demonstration. NEVER collects credentials.
    Renders a disabled form. The CTA button takes the user to a debrief page.
    Records `credential_prompt_shown`.
    """
    obj = _lookup(token)
    if obj is None:
        return _invalid_page()
    if not obj.is_usable() and obj.consumed_at is None:
        return _invalid_page()

    if obj.is_usable():
        services.record_interaction(token=obj, event_type="credential_prompt_shown")

    complete_url = f"/sim/{token}/complete/"
    html = SAFE_CREDENTIAL_PROMPT_TEMPLATE.replace("{{ complete_url }}", complete_url)
    from django.http import HttpResponse
    return HttpResponse(html, content_type="text/html; charset=utf-8")


@require_http_methods(["GET"])
def complete(request, token: str):
    """
    Records the safe `credential_prompt_interaction` and redirects to the
    debrief landing page. No data is captured from the client.
    """
    obj = _lookup(token)
    if obj is None:
        return _invalid_page()
    services.record_interaction(token=obj, event_type="credential_prompt_interaction")
    return redirect(f"/sim/{token}/")


def _invalid_page():
    from django.http import HttpResponse
    html = (
        "<!doctype html><html><head><title>Invalid simulation link</title>"
        "<style>body{font-family:system-ui;background:#0b1220;color:#e8eef7;"
        "padding:3rem;} .card{max-width:560px;margin:auto;background:#101b33;"
        "padding:2rem;border-radius:12px;border:1px solid #1e2a45;}"
        "h1{color:#7cc4ff;}</style></head><body><div class='card'>"
        "<h1>Invalid simulation link</h1>"
        "<p>This simulation link is not valid, has expired, or belongs to an "
        "unknown campaign. No action was recorded.</p>"
        "</div></body></html>"
    )
    return HttpResponse(html, status=404, content_type="text/html; charset=utf-8")
