"""An 18-year-old's partner is never the adult who makes them a child in Nebraska.

392 NAC 2-006 requires a family to have "one or more adults age 19 or older or a
minor parent(s)" and children related to them "by blood, marriage, legal
guardianship, or adoption". The model covers an 18-year-old with a special need
only when they live with such an adult or minor parent.

1. However the inputs link an 18-year-old to their spouse or partner, the model
   covers them only if another adult aged 19 or older lives with them, whatever
   the age of that adult and of a partner aged 18 or older.
2. An adult whom no input links as a partner makes the 18-year-old a covered
   child at every age from 19.
"""

from hypothesis import example, given, settings
from hypothesis import strategies as st

from policyengine_us import Simulation

YEAR = 2026
MONTH = "2026-01"
LINKS = (
    "one marital unit",
    "separate returns",
    "partner of head",
    "head with partner",
    "spouse of head",
    "head with spouse",
    "partner, no head",
    "head's partner, no head",
    "both partners, no head",
)


def is_covered(link, partner_age, adult_age):
    """Whether the 18-year-old is an eligible child."""
    people = {
        "teen": {
            "age": {YEAR: 18},
            "ne_dhhs_has_special_needs": {YEAR: True},
            "immigration_status": {YEAR: "CITIZEN"},
        }
    }
    if partner_age is not None:
        people["partner"] = {"age": {YEAR: partner_age}}
    if adult_age is not None:
        people["adult"] = {"age": {YEAR: adult_age}}
    tax_units = {name: {"members": [name]} for name in people}
    marital_units = {name: {"members": [name]} for name in people}
    if link == "one marital unit":
        marital_units["teen"]["members"].append("partner")
        del marital_units["partner"]
    elif link == "separate returns":
        for name in ("teen", "partner"):
            tax_units[name]["cohabitating_spouses"] = {YEAR: True}
    elif link is not None:
        entry = (
            "is_household_spouse"
            if "spouse" in link
            else "is_unmarried_partner_of_household_head"
        )
        head, other = ("teen", "partner")
        if not link.startswith("head"):
            head, other = other, head
        people[other][entry] = {YEAR: True}
        if link.startswith("both"):
            people[head][entry] = {YEAR: True}
        if "no head" not in link:
            people[head]["is_household_head"] = {"ETERNITY": True}
    members = {"members": list(people)}
    situation = {
        "people": people,
        "tax_units": tax_units,
        "marital_units": marital_units,
        "families": {"family": dict(members)},
        "spm_units": {"spm_unit": dict(members)},
        "households": {"household": {**members, "state_name": {YEAR: "NE"}}},
    }
    simulation = Simulation(situation=situation)
    return bool(simulation.calculate("ne_child_care_subsidy_eligible_child", MONTH)[0])


@settings(max_examples=20, deadline=None)
@example(link="one marital unit", partner_age=20, adult_age=None)
@example(link="separate returns", partner_age=20, adult_age=None)
@example(link="separate returns", partner_age=18, adult_age=45)
@example(link="partner of head", partner_age=22, adult_age=None)
@example(link="head with partner", partner_age=22, adult_age=None)
@example(link="spouse of head", partner_age=22, adult_age=45)
@example(link="head with spouse", partner_age=22, adult_age=None)
@example(link="partner, no head", partner_age=22, adult_age=None)
@example(link="partner, no head", partner_age=18, adult_age=45)
@example(link="head's partner, no head", partner_age=22, adult_age=None)
@example(link="both partners, no head", partner_age=22, adult_age=None)
@example(link="both partners, no head", partner_age=18, adult_age=45)
@given(
    link=st.sampled_from(LINKS),
    partner_age=st.integers(min_value=18, max_value=80),
    adult_age=st.none() | st.integers(min_value=19, max_value=80),
)
def test_a_partner_is_never_the_adult(link, partner_age, adult_age):
    assert is_covered(link, partner_age, adult_age) == (adult_age is not None)


@settings(max_examples=5, deadline=None)
@example(adult_age=19)
@given(adult_age=st.integers(min_value=19, max_value=80))
def test_an_adult_with_no_partner_link_counts(adult_age):
    assert is_covered(None, None, adult_age)
