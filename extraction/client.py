"""Client for the third-party API (HubSpot CRM contacts)."""
import time

import requests
from django.conf import settings


class ServiceError(Exception):
    pass


class InvalidToken(ServiceError):
    pass


def fetch_page(token, after=None, limit=100, retries=3):
    params = {"limit": limit, "properties": "email,firstname,lastname"}
    if after:
        params["after"] = after
    for attempt in range(retries + 1):
        try:
            response = requests.get(
                f"{settings.SERVICE_API_BASE_URL}/crm/v3/objects/contacts",
                headers={"Authorization": f"Bearer {token}"},
                params=params,
                timeout=15,
            )
        except requests.RequestException as exc:
            raise ServiceError("Could not reach the service provider.") from exc
        if response.status_code in (401, 403):
            raise InvalidToken("Invalid or unauthorized API token.")
        if response.status_code == 429 and attempt < retries:
            time.sleep(2 ** attempt)
            continue
        if response.status_code == 429:
            raise ServiceError("Service provider rate limit exceeded.")
        if not response.ok:
            raise ServiceError(f"Service provider returned HTTP {response.status_code}.")
        return response.json()
