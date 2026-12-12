"""Unit tests for the engine pieces added in the correctness wave (chainage, money units, schedule matching, IS codes).

@module    tests.test_engine_units
@layer     verify
@stability stable
"""

from server.intel.codes import IS
from server.intel.params import to_crore
from server.verify.evidence import value_in_quote


def test_is_code_ignores_speed_sentence() -> None:
    """'is 80 km/h' is prose, 'IS 456:2000' is a citation."""
    assert not IS.search("the design speed is 80 km/h")
    assert IS.search("as per IS 456:2000")


def test_to_crore_units() -> None:
    """Lakh, million and rupee amounts convert to crore."""
    assert abs(to_crore(500, "lakh") - 5.0) < 1e-9
    assert abs(to_crore(100, "million") - 10.0) < 1e-9


def test_value_in_quote() -> None:
    """A value must be readable in its quote."""
    assert value_in_quote(185, "Rs 185.00 crore")
    assert not value_in_quote(80, "speed is 100")
