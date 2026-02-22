"""Tests for name matching and registration normalisation."""

import pytest
from agente.utils.name_matcher import fuzzy_match_name, normalize_registration


class TestNormalizeRegistration:
    def test_uppercase_strip(self):
        assert normalize_registration(" lc71fhm ") == "LC71FHM"

    def test_remove_spaces(self):
        assert normalize_registration("LC71 FHM") == "LC71FHM"

    def test_already_normal(self):
        assert normalize_registration("LC71FHM") == "LC71FHM"


class TestFuzzyMatchName:
    KNOWN = [
        "Benjamin Angilley",
        "Simon Peter Abbott",
        "Ashley Luke Brodrick",
        "Matthew Jackman",
        "Christopher Peter Stoyles",
    ]

    def test_exact_match(self):
        assert fuzzy_match_name("Benjamin Angilley", self.KNOWN) == "Benjamin Angilley"

    def test_case_insensitive(self):
        assert fuzzy_match_name("benjamin angilley", self.KNOWN) == "Benjamin Angilley"

    def test_first_name_prefix(self):
        assert fuzzy_match_name("Ben Angilley", self.KNOWN) == "Benjamin Angilley"

    def test_token_match_middle_name(self):
        assert fuzzy_match_name("Simon Abbott", self.KNOWN) == "Simon Peter Abbott"

    def test_no_match(self):
        assert fuzzy_match_name("John Doe", self.KNOWN) is None

    def test_empty(self):
        assert fuzzy_match_name("", self.KNOWN) is None
        assert fuzzy_match_name("  ", self.KNOWN) is None
