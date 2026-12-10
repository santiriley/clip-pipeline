"""Why the Icarus preview said 'no candidates'. No network."""
from datetime import date

from capmap import yc

ICARUS = {
    "name": "Icarus",
    "slug": "icarus",
    "batch": "Fall 2025",
    "status": "Active",
    "website": "https://www.icarus.one/",
    "all_locations": "Los Angeles, CA, USA",
    "regions": ["United States of America", "America / Canada"],
}


def test_fall_2025_is_inside_the_preview_window():
    assert yc.batch_start("Fall 2025") == date(2025, 9, 1)
    assert yc.within_months("Fall 2025", date(2026, 12, 10), 24)
    assert yc.region(ICARUS) == "US"
    assert not yc.within_months("Winter 2020", date(2026, 12, 10), 24)


def test_a_named_preview_keeps_a_company_already_drafted_that_morning():
    """The Dec 10 preview asked for icarus after drafts/2026-12-10-yc-icarus.json already existed."""
    tried = {"icarus"}
    assert yc.excluded_as_repeat(ICARUS, set(), tried)
    assert yc.consider(ICARUS, date(2026, 12, 10), 24, set(), tried, skip_done=True) is False
    assert yc.consider(ICARUS, date(2026, 12, 10), 24, set(), tried, skip_done=False) is True
