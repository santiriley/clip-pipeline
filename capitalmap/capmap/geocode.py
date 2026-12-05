"""City name -> coordinates. Never trusts the model for coordinates: a bundled table of hubs, then OpenStreetMap."""
import json
import re
import time

import requests

from .config import user_agent

HUBS = {
    # US
    "san francisco": (37.7749, -122.4194), "palo alto": (37.4419, -122.1430), "menlo park": (37.4530, -122.1817),
    "mountain view": (37.3861, -122.0839), "san jose": (37.3382, -121.8863), "oakland": (37.8044, -122.2712),
    "los angeles": (34.0522, -118.2437), "santa monica": (34.0195, -118.4912), "san diego": (32.7157, -117.1611),
    "seattle": (47.6062, -122.3321), "austin": (30.2672, -97.7431), "dallas": (32.7767, -96.7970),
    "houston": (29.7604, -95.3698), "denver": (39.7392, -104.9903), "boulder": (40.0150, -105.2705),
    "chicago": (41.8781, -87.6298), "new york": (40.7128, -74.0060), "boston": (42.3601, -71.0589),
    "cambridge, ma": (42.3736, -71.1097), "washington": (38.9072, -77.0369), "arlington, va": (38.8816, -77.0910),
    "miami": (25.7617, -80.1918), "atlanta": (33.7490, -84.3880), "salt lake city": (40.7608, -111.8910),
    "toronto": (43.6532, -79.3832),
    # Europe
    "london": (51.5074, -0.1278), "paris": (48.8566, 2.3522), "berlin": (52.5200, 13.4050),
    "munich": (48.1351, 11.5820), "amsterdam": (52.3676, 4.9041), "stockholm": (59.3293, 18.0686),
    "copenhagen": (55.6761, 12.5683), "oslo": (59.9139, 10.7522), "helsinki": (60.1699, 24.9384),
    "dublin": (53.3498, -6.2603), "madrid": (40.4168, -3.7038), "barcelona": (41.3874, 2.1686),
    "lisbon": (38.7223, -9.1393), "milan": (45.4642, 9.1900), "zurich": (47.3769, 8.5417),
    "vienna": (48.2082, 16.3738), "warsaw": (52.2297, 21.0122), "tallinn": (59.4370, 24.7536),
    "brussels": (50.8503, 4.3517), "cambridge, uk": (52.2053, 0.1218), "oxford": (51.7520, -1.2577),
    "edinburgh": (55.9533, -3.1883), "hamburg": (53.5511, 9.9937), "prague": (50.0755, 14.4378),
    # Elsewhere (investors often sit here)
    "tel aviv": (32.0853, 34.7818), "singapore": (1.3521, 103.8198), "tokyo": (35.6762, 139.6503),
    "hong kong": (22.3193, 114.1694), "bangalore": (12.9716, 77.5946), "dubai": (25.2048, 55.2708),
    "abu dhabi": (24.4539, 54.3773), "riyadh": (24.7136, 46.6753), "sao paulo": (-23.5505, -46.6333),
    "mexico city": (19.4326, -99.1332), "sydney": (-33.8688, 151.2093),
}
ALIASES = {"nyc": "new york", "new york city": "new york", "sf": "san francisco", "washington, dc": "washington",
           "washington dc": "washington", "bengaluru": "bangalore", "münchen": "munich", "são paulo": "sao paulo"}


def _key(name: str, country: str = "") -> list[str]:
    n = re.sub(r"\s+", " ", name.lower().strip())
    keys = [ALIASES.get(n, n)]
    base = n.split(",")[0].strip()
    keys.append(ALIASES.get(base, base))
    if base == "cambridge":
        keys.insert(0, "cambridge, uk" if country.lower() in ("uk", "united kingdom", "england", "gb") else "cambridge, ma")
    if base == "arlington":
        keys.insert(0, "arlington, va")
    return keys


class Geocoder:
    def __init__(self, cfg):
        self.cfg = cfg
        self.cache_path = cfg["work_dir"] / "geocache.json"
        self.cache = json.loads(self.cache_path.read_text()) if self.cache_path.exists() else {}

    def __call__(self, name: str, country: str = "") -> tuple[float, float] | None:
        for k in _key(name, country):
            if k in HUBS:
                return HUBS[k]
        q = f"{name}, {country}".strip(", ")
        if q in self.cache:
            return tuple(self.cache[q]) if self.cache[q] else None
        try:
            time.sleep(1.1)  # Nominatim usage policy: max 1 request per second
            r = requests.get(
                "https://nominatim.openstreetmap.org/search",
                params={"q": q, "format": "json", "limit": 1},
                headers={"User-Agent": user_agent(self.cfg)},
                timeout=20,
            )
            hits = r.json() if r.ok else []
            res = (float(hits[0]["lat"]), float(hits[0]["lon"])) if hits else None
        except Exception:
            res = None
        self.cache[q] = res
        self.cache_path.write_text(json.dumps(self.cache, indent=1))
        return res
