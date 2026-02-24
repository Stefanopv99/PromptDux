"""
Supabase client using direct REST API calls via httpx.

The supabase-py SDK does not support the newer sb_publishable_* key format
on Python 3.14 + Windows without C++ build tools. We call the Supabase
Auth and PostgREST APIs directly instead — identical functionality.
"""
import os
import httpx
from datetime import date


def _headers(access_token: str | None = None) -> dict:
    key = os.getenv("SUPABASE_KEY", "")
    token = access_token if access_token else key
    return {
        "apikey": key,
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
    }


def _base_url() -> str:
    return os.getenv("SUPABASE_URL", "")


# ── Auth ─────────────────────────────────────────────────────────────────────

def sign_up(email: str, password: str, full_name: str) -> dict:
    """Register a new user. Returns the user dict on success."""
    res = httpx.post(
        f"{_base_url()}/auth/v1/signup",
        headers=_headers(),
        json={"email": email, "password": password, "data": {"full_name": full_name}},
    )
    data = res.json()
    if res.status_code not in (200, 201):
        raise Exception(data.get("msg") or data.get("error_description") or data.get("message") or "Sign up failed")
    return data


def sign_in(email: str, password: str) -> dict:
    """Sign in with email + password. Returns session dict with access_token etc."""
    res = httpx.post(
        f"{_base_url()}/auth/v1/token?grant_type=password",
        headers=_headers(),
        json={"email": email, "password": password},
    )
    data = res.json()
    if res.status_code != 200:
        raise Exception(data.get("error_description") or data.get("msg") or "Invalid credentials")
    return data  # keys: access_token, refresh_token, user


def sign_out(access_token: str) -> None:
    httpx.post(f"{_base_url()}/auth/v1/logout", headers=_headers(access_token))


# ── Database ──────────────────────────────────────────────────────────────────

def get_prompts_used_today(user_id: str, access_token: str) -> int:
    """Return how many prompts the user has generated today (0 if none)."""
    try:
        today = date.today().isoformat()
        res = httpx.get(
            f"{_base_url()}/rest/v1/prompt_usage",
            headers={**_headers(access_token), "Accept": "application/json"},
            params={"user_id": f"eq.{user_id}", "date": f"eq.{today}", "select": "count"},
        )
        data = res.json()
        if res.status_code == 200 and data:
            return data[0].get("count", 0)
        return 0
    except Exception:
        return 0


def increment_prompt_usage(user_id: str, access_token: str) -> None:
    """Increment today's prompt count for the user, inserting a row if needed."""
    try:
        today = date.today().isoformat()
        hdrs = {**_headers(access_token), "Accept": "application/json"}

        res = httpx.get(
            f"{_base_url()}/rest/v1/prompt_usage",
            headers=hdrs,
            params={"user_id": f"eq.{user_id}", "date": f"eq.{today}"},
        )
        rows = res.json() if res.status_code == 200 else []

        if rows:
            new_count = rows[0].get("count", 0) + 1
            httpx.patch(
                f"{_base_url()}/rest/v1/prompt_usage",
                headers={**_headers(access_token), "Prefer": "return=minimal"},
                params={"user_id": f"eq.{user_id}", "date": f"eq.{today}"},
                json={"count": new_count},
            )
        else:
            httpx.post(
                f"{_base_url()}/rest/v1/prompt_usage",
                headers={**_headers(access_token), "Prefer": "return=minimal"},
                json={"user_id": user_id, "date": today, "count": 1},
            )
    except Exception:
        pass  # Never block generation due to tracking errors
