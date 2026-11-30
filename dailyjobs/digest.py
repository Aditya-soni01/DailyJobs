"""Digest rendering (HTML email + plain-text for --dry-run) and Gmail delivery."""

import datetime as dt
import html
import os
import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText


def print_digest(jobs, errors, label):
    """Print a plain-text digest to stdout for --dry-run mode."""
    print(f"\n{'='*60}")
    print(f"  Remote {label} Digest — {dt.date.today():%d %b %Y}")
    print(f"  {len(jobs)} new roles")
    print(f"{'='*60}\n")
    for n, j in enumerate(jobs, 1):
        posted = j["posted"].strftime("%d %b") if j["posted"] else "—"
        fit = f"  Gemini fit: {j['fit']}% — {j['why']}" if j.get("fit") else ""
        print(f"{n:2}. {j['title']} @ {j['company']}")
        print(f"    {j['location']} · {j['source']} · {posted} · score {j['score']}")
        if j["matched_skills"]:
            print(f"    Skills: {', '.join(j['matched_skills'][:8])}")
        if fit:
            print(f"   {fit}")
        print(f"    {j['url']}")
        print()
    if errors:
        print(f"Sources that failed: {'; '.join(errors)}")


def build_html(jobs, errors, heading):
    today = dt.date.today().strftime("%A, %d %b %Y")
    rows = []
    for n, j in enumerate(jobs, 1):
        fit = f'<b>{j["fit"]}%</b> · ' if j.get("fit") is not None else ""
        why = (f'<div style="color:#555;font-size:13px;margin-top:2px">'
               f'{html.escape(j["why"])}</div>') if j.get("why") else ""
        skills = ", ".join(j["matched_skills"][:8])
        posted = j["posted"].strftime("%d %b") if j["posted"] else "—"
        rows.append(f"""
        <tr>
          <td style="padding:10px 8px;border-bottom:1px solid #eee;vertical-align:top">
            <div style="font-size:15px">
              {n}. <a href="{html.escape(j['url'])}" style="color:#0b5cff;text-decoration:none">
              {html.escape(j['title'])}</a>
            </div>
            <div style="color:#222;font-size:13px">{html.escape(j['company'])} ·
              {html.escape(str(j['location']))[:40]} · {j['source']} · {posted}</div>
            <div style="color:#777;font-size:12px;margin-top:2px">{fit}match {j['score']} ·
              {html.escape(skills)}</div>
            {why}
          </td>
        </tr>""")
    err = ""
    if errors:
        err = ('<p style="color:#b00;font-size:12px">Sources that failed today: '
               + "; ".join(html.escape(e) for e in errors) + "</p>")
    return f"""
    <div style="font-family:-apple-system,Segoe UI,Roboto,sans-serif;max-width:640px;margin:auto">
      <h2 style="margin-bottom:0">{html.escape(heading)} — {today}</h2>
      <p style="color:#666;margin-top:4px">{len(jobs)} new matches for your profile.</p>
      <table style="width:100%;border-collapse:collapse">{''.join(rows)}</table>
      {err}
      <p style="color:#999;font-size:11px;margin-top:18px">
        Auto-generated digest. Edit the profiles in dailyjobs/profiles.py to retune.</p>
    </div>"""


def resolve_recipient(profile):
    """Recipient for a profile; None means "use MAIL_TO, else GMAIL_USER"."""
    if not profile.mail_to_env:
        return None
    return os.environ.get(profile.mail_to_env, profile.mail_to_default)


def send_email(html_body, job_count, to=None, subject=None):
    user = os.environ.get("GMAIL_USER", "")
    pw = os.environ.get("GMAIL_APP_PASSWORD", "")
    if not user or not pw:
        raise RuntimeError(
            "GMAIL_USER or GMAIL_APP_PASSWORD secret is not set in GitHub Actions. "
            "Go to Repo → Settings → Secrets and variables → Actions and add them."
        )
    to = to or os.environ.get("MAIL_TO", user)
    subject = subject or f"[Jobs] {job_count} remote roles — {dt.date.today():%d %b}"

    msg = MIMEMultipart("alternative")
    msg["Subject"] = subject
    msg["From"] = user
    msg["To"] = to
    msg.attach(MIMEText("Open in an HTML-capable client.", "plain"))
    msg.attach(MIMEText(html_body, "html"))

    print(f"[info] connecting to smtp.gmail.com:465 as {user} → sending to {to}")
    with smtplib.SMTP_SSL("smtp.gmail.com", 465) as server:
        server.login(user, pw)
        server.sendmail(user, [a.strip() for a in to.split(",")], msg.as_string())
    print(f"[ok]   emailed {job_count} jobs to {to}")
