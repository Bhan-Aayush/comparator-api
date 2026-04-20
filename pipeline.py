from datetime import datetime, timedelta
import hashlib
import json
import os

import requests as http_requests
from supabase import create_client

# Supabase config (archive storage)
SUPABASE_URL = os.getenv("SUPABASE_URL", "https://xxxx.supabase.co")
SUPABASE_KEY = os.getenv("SUPABASE_KEY", "your-anon-key")

# Netlify config (live hosting)
NETLIFY_TOKEN = os.getenv("NETLIFY_TOKEN", "")
NETLIFY_SITE_ID = os.getenv("NETLIFY_SITE_ID", "")

_supabase = None


def _get_supabase():
    global _supabase
    if _supabase is None:
        if SUPABASE_URL == "https://xxxx.supabase.co" or SUPABASE_KEY == "your-anon-key":
            raise ValueError(
                "Set SUPABASE_URL and SUPABASE_KEY in env vars or update placeholders"
            )
        _supabase = create_client(SUPABASE_URL, SUPABASE_KEY)
    return _supabase


def deploy_to_netlify(html_content: str) -> str:
    """Deploy a single index.html to an existing Netlify site. Returns the live URL."""
    if not NETLIFY_TOKEN or not NETLIFY_SITE_ID:
        raise ValueError("Set NETLIFY_TOKEN and NETLIFY_SITE_ID env vars")

    encoded = html_content.encode("utf-8")
    sha1 = hashlib.sha1(encoded).hexdigest()
    api = "https://api.netlify.com/api/v1"
    headers = {"Authorization": f"Bearer {NETLIFY_TOKEN}"}

    resp = http_requests.post(
        f"{api}/sites/{NETLIFY_SITE_ID}/deploys",
        headers={**headers, "Content-Type": "application/json"},
        json={"files": {"/index.html": sha1}},
        timeout=30,
    )
    resp.raise_for_status()
    deploy = resp.json()
    deploy_id = deploy["id"]

    resp = http_requests.put(
        f"{api}/deploys/{deploy_id}/files/index.html",
        headers={**headers, "Content-Type": "application/octet-stream"},
        data=encoded,
        timeout=60,
    )
    resp.raise_for_status()

    return deploy.get("ssl_url") or deploy.get("url")


def archive_to_supabase(html_content: str, user_id: str, query_name: str) -> str:
    """Upload a timestamped archive copy to Supabase Storage. Returns the URL."""
    sb = _get_supabase()
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = f"{user_id}/{query_name}_{timestamp}.html"

    sb.storage.from_("reports").upload(
        path=filename,
        file=html_content.encode("utf-8"),
        file_options={"content-type": "text/html"},
    )
    return sb.storage.from_("reports").get_public_url(filename)


def cleanup_old_reports(user_id: str, days: int = 30) -> None:
    sb = _get_supabase()
    files = sb.storage.from_("reports").list(user_id)
    cutoff = datetime.now() - timedelta(days=days)

    for f in files:
        created_at = f.get("created_at")
        name = f.get("name")
        if not created_at or not name:
            continue
        created = datetime.fromisoformat(created_at.replace("Z", ""))
        if created < cutoff:
            sb.storage.from_("reports").remove([f"{user_id}/{name}"])
            print(f"Deleted: {name}")


def run_pipeline(
    html_path: str,
    user_id: str,
    query_name: str,
    cleanup_days: int = 30,
) -> dict:
    with open(html_path, "r", encoding="utf-8") as file_handle:
        html = file_handle.read()

    live_url = deploy_to_netlify(html)
    archive_url = archive_to_supabase(html, user_id=user_id, query_name=query_name)
    cleanup_old_reports(user_id, days=cleanup_days)

    return {
        "live_url": live_url,
        "archive_url": archive_url,
        "user_id": user_id,
        "query_name": query_name,
    }


if __name__ == "__main__":
    html_path = os.getenv("REPORT_HTML_PATH", "open_webui_comparator_report.html")
    user_id = os.getenv("REPORT_USER_ID", "aayush")
    query_name = os.getenv("REPORT_QUERY_NAME", "chang-epi-hali7")
    cleanup_days = int(os.getenv("REPORT_CLEANUP_DAYS", "30"))

    result = run_pipeline(
        html_path=html_path,
        user_id=user_id,
        query_name=query_name,
        cleanup_days=cleanup_days,
    )

    print("Live URL (use in Copilot Studio):", result["live_url"])
    print("Archive URL (Supabase):", result["archive_url"])
    print(json.dumps(result))
