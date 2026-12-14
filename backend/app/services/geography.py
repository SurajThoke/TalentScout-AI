"""Match US state components and Adzuna's country-first area hierarchy."""
import re

from app.services.deduplication import norm

_STATES = """AL Alabama|AK Alaska|AZ Arizona|AR Arkansas|CA California|CO Colorado|CT Connecticut
DE Delaware|DC District of Columbia|FL Florida|GA Georgia|HI Hawaii|ID Idaho|IL Illinois
IN Indiana|IA Iowa|KS Kansas|KY Kentucky|LA Louisiana|ME Maine|MD Maryland|MA Massachusetts
MI Michigan|MN Minnesota|MS Mississippi|MO Missouri|MT Montana|NE Nebraska|NV Nevada
NH New Hampshire|NJ New Jersey|NM New Mexico|NY New York|NC North Carolina|ND North Dakota
OH Ohio|OK Oklahoma|OR Oregon|PA Pennsylvania|RI Rhode Island|SC South Carolina|SD South Dakota
TN Tennessee|TX Texas|UT Utah|VT Vermont|VA Virginia|WA Washington|WV West Virginia
WI Wisconsin|WY Wyoming"""
STATES = {alias: item[:2] for item in _STATES.replace("\n", "|").split("|")
          for alias in (item[:2].lower(), item[3:].lower())}
US = {"us", "usa", "united states", "united states of america", "u s", "u s a"}
FOREIGN = {"canada", "mexico", "india", "australia", "united kingdom", "uk", "germany", "france"}


def components(value):
    parts = [norm(x) for x in (value or "").split(",") if norm(x)]
    if parts and parts[-1] in US:
        parts.pop()
    if parts:
        parts[-1] = re.sub(r"\s+(?:us|usa|united states(?: of america)?)$", "", parts[-1])
        parts[-1] = re.sub(r"\s+\d{5}(?: \d{4})?$", "", parts[-1])
        last = parts[-1].split()
        if parts[-1] not in STATES:
            for n in (2, 1):
                suffix = " ".join(last[-n:])
                if len(last) > n and suffix in STATES:
                    parts[-1:] = [" ".join(last[:-n]), suffix]
                    break
    return parts


def us_match(posting, requested):
    """Return score, explanation and hard exclusion. No city-to-state guessing."""
    target = components(requested)
    parts = components(posting.location)
    area = [norm(x) for x in posting.location_area]
    if (area and area[0] in FOREIGN) or (parts and parts[-1] in FOREIGN):
        return 0, "Non-US location metadata", True
    if area and area[0] not in US and area[0] not in STATES:
        return None, "Unrecognized country hierarchy", False
    if not posting.country_code and not (area and area[0] in US):
        return None, "Country unconfirmed", False
    if area and area[0] in US:
        area = area[1:]
    if not target:
        return 100, "US market confirmed", False
    required = STATES.get(target[-1])
    hierarchy = STATES.get(area[0]) if area else None
    if area and area[0] in FOREIGN:
        return 0, "Non-US location metadata", True
    display = STATES.get(parts[-1]) if parts else None
    if hierarchy and display and hierarchy != display:
        return 0, "Conflicting state metadata", True
    found = hierarchy or display
    if required:
        if found and found != required:
            return 0, f"Outside requested state ({found} vs {required})", True
        if not found:
            if not parts or parts == ["remote"]:
                return None, "State metadata missing", False
            return 0, f"State {required} unconfirmed", False
        target = target[:-1]
        if not target:
            return 100, f"State {required} confirmed by " + ("area" if hierarchy else "display"), False
    if all(part in parts or part in area for part in target):
        return 100, "Requested locality confirmed", False
    return (0 if parts or area else None), "Requested locality unconfirmed", False
