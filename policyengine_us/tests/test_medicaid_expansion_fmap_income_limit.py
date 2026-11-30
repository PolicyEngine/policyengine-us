"""Check the state coverage and timing of the expansion FMAP income limits."""

import pytest
from policyengine_core.parameters import Parameter

from policyengine_us.system import system
from policyengine_us.tools.parameters import FIRST_MODELED_YEAR


GROUP_LIMIT = system.parameters.gov.hhs.medicaid.cost_share.expansion_fmap_income_limit
ADULT_LIMIT = (
    system.parameters.gov.hhs.medicaid.eligibility.categories.adult.income_limit
)


def test_adult_and_expansion_fmap_limits_cover_the_same_states():
    assert set(GROUP_LIMIT.children) == set(ADULT_LIMIT.children)


def _indiana_limit_mismatches(adult_limit, group_limit):
    first_instant = f"{FIRST_MODELED_YEAR}-01-01"
    historical_limit = group_limit(first_instant)
    instants = {first_instant}
    instants.update(
        value.instant_str
        for parameter in (adult_limit, group_limit)
        for value in parameter.values_list
        if value.instant_str >= first_instant
    )

    mismatches = {}
    for instant in sorted(instants):
        adult = adult_limit(instant)
        group = group_limit(instant)
        # The historical Indiana parameters describe the same adult group.
        # After both series leave that limit, a higher optional group may
        # use a different limit.
        if historical_limit not in (adult, group):
            break
        if adult != group:
            mismatches[instant] = (adult, group)
    return mismatches


def test_indiana_limits_agree_during_the_historical_exception():
    assert not _indiana_limit_mismatches(ADULT_LIMIT.IN, GROUP_LIMIT.IN)


@pytest.mark.parametrize(
    ("adult_change", "group_change", "expected"),
    [
        ({"2021-07-01": 1.38}, {"2021-10-01": 1.38}, {"2021-07-01": (1.38, 1.39)}),
        ({"2021-10-01": 1.38}, {"2021-07-01": 1.38}, {"2021-07-01": (1.39, 1.38)}),
        ({"2021-10-01": 1.40}, {"2021-10-01": 1.38}, {}),
    ],
    ids=["adult-limit-moves-first", "group-limit-moves-first", "higher-optional-group"],
)
def test_indiana_guard_checks_effective_dates(adult_change, group_change, expected):
    first_instant = f"{FIRST_MODELED_YEAR}-01-01"
    adult = Parameter("adult", data={"values": {first_instant: 1.39, **adult_change}})
    group = Parameter("group", data={"values": {first_instant: 1.39, **group_change}})
    assert _indiana_limit_mismatches(adult, group) == expected
