"""Writer pieces that need no API: the source-verified X handle. (The hook rules are prompt text.)"""
from capmap.write import STYLE, Draft, verified_handle


def test_handle_must_be_printed_in_the_source():
    text = "Pangram (@PangramLabs on X) raised $50M. Follow https://x.com/max_spero_ for more."
    assert verified_handle("@pangramlabs", [text]) == "@pangramlabs"
    assert verified_handle("max_spero_", [text]) == "@max_spero_"
    assert verified_handle("@pangram", [text]) == ""  # a prefix of a printed handle is not a match
    assert verified_handle("@a16z", [text]) == ""  # true, but not in this source: untagged
    assert verified_handle("", [text]) == ""
    assert verified_handle("not a handle!", [text]) == ""
    assert verified_handle("@acme", ["email us at hello@acme.com"]) == ""  # an email address is not a handle


def test_prompt_carries_the_hook_rules_and_field_defaults():
    assert "spoken by the end of the second sentence" in STYLE
    assert Draft.model_fields["company_x_handle"].default == ""
