"""External text is evidence only and never enters model messages."""

import hashlib
import json
import re
from datetime import datetime, timezone
from urllib.parse import parse_qsl, urlsplit

from pydantic import AwareDatetime, TypeAdapter, ValidationError

from app.schemas import JobPosting, SalaryRecord
from app.schemas.common import SalarySource, vacancy_url

DATE = TypeAdapter(AwareDatetime)



def text(value):
    if not isinstance(value, str):
        return None
    # Provider data can echo an authenticated URL, even inside a description.
    value = re.sub(r"(?i)https?://\S*(?:app_key|app_id|access_token)=\S+", "[redacted]", value)
    return value.strip() or None


def display(value):
    return text(value.get("display_name")) if isinstance(value, dict) else None


def normalize(rows, country):
    now = datetime.now(timezone.utc)
    records, warnings = [], []

    def warn(message):
        if message not in warnings:
            warnings.append(message)

    for row in rows:
        if not isinstance(row, dict) or not (title := text(row.get("title"))):
            warn("Skipped malformed posting without title.")
            continue
        key = row.get("id")
        key = str(key) if type(key) is int else text(key)
        company, place = display(row.get("company")), display(row.get("location"))
        location = row.get("location")
        provider_country = text(location.get("country_code")) if isinstance(location, dict) else None
        provider_country = provider_country or text(row.get("country_code"))
        market = provider_country.upper() if provider_country and re.fullmatch("[a-zA-Z]{2}", provider_country) else country
        area = location.get("area") if isinstance(location, dict) else None
        # Preserve the provider's country/state hierarchy separately from the display label.
        if not isinstance(area, list) or not all(text(part) for part in area):
            area = []
        else:
            area = [text(part) for part in area]
        description = text(row.get("description"))
        url, published = None, None
        safe = True
        if isinstance(row.get("redirect_url"), str) and (link := row["redirect_url"].strip()):
            try:
                parts = urlsplit(link)
                if parts.hostname == "api.adzuna.com":
                    raise ValueError
                url = vacancy_url(link, sanitize=True)
                retained = parse_qsl(urlsplit(url).query)
                safe = not parts.fragment and all(
                    (k, v) in retained or k.lower().startswith("utm_") or k.lower() in {"gclid", "fbclid"}
                    for k, v in parse_qsl(parts.query, keep_blank_values=True))
                if not safe:
                    warn("Removed source URL parameters. Link may require them.")
            except ValueError:
                warn("Excluded invalid source URL.")
        if row.get("created") is not None:
            try:
                published = DATE.validate_python(row["created"])
            except ValidationError:
                warn("Excluded invalid publication date.")
        if key:
            identity = "id:" + key
        else:
            warn("Missing provider ID. Used deterministic fingerprint.")
            identity = "fallback:" + json.dumps([country, url, title, company, place, area,
                                                  str(published), description])
        salary = None
        if any(row.get(k) is not None for k in ("salary_min", "salary_max", "salary_is_predicted")):
            salary = SalaryRecord(minimum=row.get("salary_min"), maximum=row.get("salary_max"),
                                  provider_estimate=row.get("salary_is_predicted"))
            if salary.provider_estimate:
                salary.source = SalarySource.PROVIDER_ESTIMATED
            if salary.malformed or salary.range_issue == "Reversed range":
                warn("Unusable salary fields retained for review.")
        records.append(JobPosting(
            provider="adzuna", provider_job_id=key, title=title,
            posting_id="adzuna:" + hashlib.sha256(identity.encode()).hexdigest(),
            company_name=company, location=place, location_area=area, country_code=market, description=description,
            source_url=url, url_identity_safe=safe, published_at=published, retrieved_at=now, salary=salary,
            employment_type=text(row.get("contract_type")) or text(row.get("contract_time")),
            contract_time=text(row.get("contract_time")),
        ))
    return records, warnings
