"""Reference tables: GST state codes, PAN holder types, postal zones, state-name matching."""

from __future__ import annotations

import re

# GST state / union territory codes (first two digits of a GSTIN).
GST_STATE_CODES: dict[str, str] = {
    "01": "Jammu and Kashmir",
    "02": "Himachal Pradesh",
    "03": "Punjab",
    "04": "Chandigarh",
    "05": "Uttarakhand",
    "06": "Haryana",
    "07": "Delhi",
    "08": "Rajasthan",
    "09": "Uttar Pradesh",
    "10": "Bihar",
    "11": "Sikkim",
    "12": "Arunachal Pradesh",
    "13": "Nagaland",
    "14": "Manipur",
    "15": "Mizoram",
    "16": "Tripura",
    "17": "Meghalaya",
    "18": "Assam",
    "19": "West Bengal",
    "20": "Jharkhand",
    "21": "Odisha",
    "22": "Chhattisgarh",
    "23": "Madhya Pradesh",
    "24": "Gujarat",
    "25": "Daman and Diu",
    "26": "Dadra and Nagar Haveli and Daman and Diu",
    "27": "Maharashtra",
    "28": "Andhra Pradesh (before 2014 reorganisation)",
    "29": "Karnataka",
    "30": "Goa",
    "31": "Lakshadweep",
    "32": "Kerala",
    "33": "Tamil Nadu",
    "34": "Puducherry",
    "35": "Andaman and Nicobar Islands",
    "36": "Telangana",
    "37": "Andhra Pradesh",
    "38": "Ladakh",
    "96": "Other Country",
    "97": "Other Territory",
    "99": "Centre Jurisdiction",
}

# Fourth character of a PAN: the type of holder.
PAN_HOLDER_TYPES: dict[str, str] = {
    "P": "Individual",
    "C": "Company",
    "H": "Hindu Undivided Family (HUF)",
    "F": "Firm / Limited Liability Partnership",
    "A": "Association of Persons (AOP)",
    "T": "Trust",
    "B": "Body of Individuals (BOI)",
    "L": "Local Authority",
    "J": "Artificial Juridical Person",
    "G": "Government",
}

# First digit of a PIN code: the postal zone.
POSTAL_ZONES: dict[str, str] = {
    "1": "Northern: Delhi, Haryana, Punjab, Himachal Pradesh, Jammu and Kashmir, Ladakh, Chandigarh",
    "2": "Northern: Uttar Pradesh, Uttarakhand",
    "3": "Western: Rajasthan, Gujarat, Dadra and Nagar Haveli and Daman and Diu",
    "4": "Western: Maharashtra, Goa, Madhya Pradesh, Chhattisgarh",
    "5": "Southern: Andhra Pradesh, Telangana, Karnataka",
    "6": "Southern: Tamil Nadu, Kerala, Puducherry, Lakshadweep",
    "7": "Eastern: West Bengal, Odisha, Assam, Sikkim, North-Eastern states, Andaman and Nicobar Islands",
    "8": "Eastern: Bihar, Jharkhand",
    "9": "Army Postal Service / Field Post Office",
}

# States served by each postal zone, for an offline cross-check when the PIN code
# service is unreachable. Puducherry is in two zones: Yanam has 533xxx PIN codes.
POSTAL_ZONE_STATES: dict[str, tuple[str, ...]] = {
    "1": ("Delhi", "Haryana", "Punjab", "Himachal Pradesh", "Jammu and Kashmir", "Ladakh", "Chandigarh"),
    "2": ("Uttar Pradesh", "Uttarakhand"),
    "3": ("Rajasthan", "Gujarat", "Dadra and Nagar Haveli and Daman and Diu"),
    "4": ("Maharashtra", "Goa", "Madhya Pradesh", "Chhattisgarh"),
    "5": ("Andhra Pradesh", "Telangana", "Karnataka", "Puducherry"),
    "6": ("Tamil Nadu", "Kerala", "Puducherry", "Lakshadweep"),
    "7": ("West Bengal", "Odisha", "Assam", "Sikkim", "Arunachal Pradesh", "Nagaland", "Manipur",
          "Mizoram", "Tripura", "Meghalaya", "Andaman and Nicobar Islands"),
    "8": ("Bihar", "Jharkhand"),
}

# Spellings that differ between sources, mapped to one canonical key.
_STATE_ALIASES: dict[str, str] = {
    "orissa": "odisha",
    "pondicherry": "puducherry",
    "nctofdelhi": "delhi",
    "newdelhi": "delhi",
    "andamanandnicobar": "andamanandnicobarislands",
    "andamannicobarislands": "andamanandnicobarislands",
    "jammukashmir": "jammuandkashmir",
    "dadranagarhaveli": "dadraandnagarhavelianddamananddiu",
    "dadraandnagarhaveli": "dadraandnagarhavelianddamananddiu",
    "damananddiu": "dadraandnagarhavelianddamananddiu",
    "andhrapradeshbeforereorganisation": "andhrapradesh",
    "uttaranchal": "uttarakhand",
    "tamilnadu": "tamilnadu",
}


def state_key(name: str | None) -> str | None:
    """Normalise a state name so that 'TAMIL NADU', 'Tamil Nadu' and 'Tamilnadu' compare equal."""
    if not name:
        return None
    key = re.sub(r"[^a-z]", "", name.lower().replace("&", "and"))
    return _STATE_ALIASES.get(key, key) or None


def state_in_postal_zone(state: str | None, pincode: str) -> bool | None:
    """Whether a state is served by the postal zone of a PIN code (its first digit).

    Returns None when this cannot be decided, e.g. Army Postal Service PIN codes or an
    unknown state.
    """
    zone = POSTAL_ZONE_STATES.get(pincode[:1])
    key = state_key(state)
    if not zone or not key:
        return None
    return key in {state_key(s) for s in zone}
