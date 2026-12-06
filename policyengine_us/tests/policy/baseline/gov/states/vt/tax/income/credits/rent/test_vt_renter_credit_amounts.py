"""Check Vermont renter credit amounts against county source schedules.

Use the Department of Taxes' whole-dollar amounts through four bedrooms.
For five through eight, use the published HUD four-bedroom rent with HUD's
15% increment per additional bedroom. Franklin and Grand Isle use an
equal-weight mean of the twelve HUD areas for these larger rents.

The full and phase-out tests cover every county and bedroom count from one
to eight for 2021-2025. Check both whole-dollar rounding steps and apply the
statutory maximum after any phase-out.
"""

from fractions import Fraction

import numpy as np
import pytest

from policyengine_us import Simulation
from policyengine_us.system import system

# Hypothesis is a dev extra; skip rather than fail collection without it.
hypothesis = pytest.importorskip("hypothesis")
st = pytest.importorskip("hypothesis.strategies")

YEARS = range(2021, 2026)
SIZES = range(1, 9)
LIMITS = system.parameters.gov.states.vt.tax.income.credits.renter.income_limit_ami

# Department credit amounts for one to four bedrooms.
# 2021: 2021 Renter Credit Website Calculator (_8); 2022: 2022 calculator (_1);
# 2023-2025: each year's calculator. Read from the workbooks, not retyped.
DEPARTMENT_CREDIT_AMOUNTS = {
    2021: {
        "ADDISON_COUNTY_VT": (1_015, 1_270, 1_586, 1_722),
        "BENNINGTON_COUNTY_VT": (983, 1_128, 1_524, 1_530),
        "CALEDONIA_COUNTY_VT": (887, 1_010, 1_256, 1_717),
        "CHITTENDEN_COUNTY_VT": (1_518, 1_954, 2_430, 2_500),
        "ESSEX_COUNTY_VT": (700, 889, 1_182, 1_231),
        "FRANKLIN_COUNTY_VT": (972, 1_200, 1_549, 1_703),
        "GRAND_ISLE_COUNTY_VT": (972, 1_200, 1_549, 1_703),
        "LAMOILLE_COUNTY_VT": (952, 1_219, 1_517, 1_654),
        "ORANGE_COUNTY_VT": (894, 1_178, 1_500, 1_622),
        "ORLEANS_COUNTY_VT": (826, 941, 1_279, 1_466),
        "RUTLAND_COUNTY_VT": (935, 1_102, 1_502, 1_654),
        "WASHINGTON_COUNTY_VT": (989, 1_303, 1_630, 1_838),
        "WINDHAM_COUNTY_VT": (958, 1_192, 1_482, 1_616),
        "WINDSOR_COUNTY_VT": (1_004, 1_208, 1_699, 1_729),
    },
    2022: {
        "ADDISON_COUNTY_VT": (1_054, 1_340, 1_715, 1_818),
        "BENNINGTON_COUNTY_VT": (986, 1_222, 1_604, 1_656),
        "CALEDONIA_COUNTY_VT": (924, 1_052, 1_301, 1_801),
        "CHITTENDEN_COUNTY_VT": (1_396, 1_800, 2_225, 2_441),
        "ESSEX_COUNTY_VT": (785, 937, 1_238, 1_302),
        "FRANKLIN_COUNTY_VT": (1_006, 1_242, 1_602, 1_773),
        "GRAND_ISLE_COUNTY_VT": (1_006, 1_242, 1_602, 1_773),
        "LAMOILLE_COUNTY_VT": (967, 1_273, 1_612, 1_727),
        "ORANGE_COUNTY_VT": (952, 1_252, 1_565, 1_723),
        "ORLEANS_COUNTY_VT": (896, 1_021, 1_358, 1_493),
        "RUTLAND_COUNTY_VT": (1_001, 1_177, 1_613, 1_944),
        "WASHINGTON_COUNTY_VT": (1_043, 1_373, 1_745, 1_861),
        "WINDHAM_COUNTY_VT": (1_048, 1_307, 1_615, 1_772),
        "WINDSOR_COUNTY_VT": (1_069, 1_253, 1_745, 1_788),
    },
    2023: {
        "ADDISON_COUNTY_VT": (1_136, 1_430, 1_859, 1_921),
        "BENNINGTON_COUNTY_VT": (1_063, 1_344, 1_746, 1_894),
        "CALEDONIA_COUNTY_VT": (1_014, 1_145, 1_400, 1_950),
        "CHITTENDEN_COUNTY_VT": (1_486, 1_938, 2_378, 2_500),
        "ESSEX_COUNTY_VT": (895, 1_012, 1_372, 1_403),
        "FRANKLIN_COUNTY_VT": (1_103, 1_358, 1_749, 1_904),
        "GRAND_ISLE_COUNTY_VT": (1_103, 1_358, 1_749, 1_904),
        "LAMOILLE_COUNTY_VT": (1_056, 1_390, 1_853, 1_867),
        "ORANGE_COUNTY_VT": (1_028, 1_350, 1_712, 1_813),
        "ORLEANS_COUNTY_VT": (1_013, 1_144, 1_489, 1_582),
        "RUTLAND_COUNTY_VT": (1_093, 1_306, 1_728, 2_190),
        "WASHINGTON_COUNTY_VT": (1_144, 1_506, 1_901, 2_028),
        "WINDHAM_COUNTY_VT": (1_134, 1_380, 1_711, 1_854),
        "WINDSOR_COUNTY_VT": (1_178, 1_355, 1_843, 1_850),
    },
    2024: {
        "ADDISON_COUNTY_VT": (1_274, 1_598, 2_089, 2_129),
        "BENNINGTON_COUNTY_VT": (1_207, 1_489, 1_970, 2_315),
        "CALEDONIA_COUNTY_VT": (1_106, 1_282, 1_668, 1_988),
        "CHITTENDEN_COUNTY_VT": (1_729, 2_264, 2_500, 2_500),
        "ESSEX_COUNTY_VT": (1_001, 1_123, 1_561, 1_583),
        "FRANKLIN_COUNTY_VT": (1_254, 1_540, 1_996, 2_160),
        "GRAND_ISLE_COUNTY_VT": (1_254, 1_540, 1_996, 2_160),
        "LAMOILLE_COUNTY_VT": (1_180, 1_549, 2_056, 2_063),
        "ORANGE_COUNTY_VT": (1_204, 1_493, 1_921, 2_005),
        "ORLEANS_COUNTY_VT": (1_156, 1_297, 1_681, 1_829),
        "RUTLAND_COUNTY_VT": (1_196, 1_469, 1_873, 2_405),
        "WASHINGTON_COUNTY_VT": (1_327, 1_744, 2_198, 2_370),
        "WINDHAM_COUNTY_VT": (1_309, 1_608, 1_986, 2_142),
        "WINDSOR_COUNTY_VT": (1_363, 1_560, 2_070, 2_077),
    },
    2025: {
        "ADDISON_COUNTY_VT": (1_324, 1_692, 2_112, 2_394),
        "BENNINGTON_COUNTY_VT": (1_283, 1_470, 2_051, 2_383),
        "CALEDONIA_COUNTY_VT": (1_091, 1_310, 1_765, 1_873),
        "CHITTENDEN_COUNTY_VT": (1_771, 2_323, 2_500, 2_500),
        "ESSEX_COUNTY_VT": (1_025, 1_135, 1_591, 1_621),
        "FRANKLIN_COUNTY_VT": (1_269, 1_558, 2_025, 2_195),
        "GRAND_ISLE_COUNTY_VT": (1_269, 1_558, 2_025, 2_195),
        "LAMOILLE_COUNTY_VT": (1_169, 1_534, 2_064, 2_071),
        "ORANGE_COUNTY_VT": (1_241, 1_511, 1_976, 2_072),
        "ORLEANS_COUNTY_VT": (1_146, 1_319, 1_717, 1_894),
        "RUTLAND_COUNTY_VT": (1_198, 1_508, 1_861, 2_330),
        "WASHINGTON_COUNTY_VT": (1_298, 1_703, 2_116, 2_372),
        "WINDHAM_COUNTY_VT": (1_334, 1_625, 2_022, 2_154),
        "WINDSOR_COUNTY_VT": (1_352, 1_561, 2_030, 2_088),
    },
}
COUNTIES = sorted(DEPARTMENT_CREDIT_AMOUNTS[2025])


# HUD Fair Market Rent Schedules, Vermont pages, FY2021 through FY2025.
# Burlington's HUD area includes Chittenden, Franklin and Grand Isle.
HUD_FOUR_BEDROOM_RENTS = {
    "ADDISON_COUNTY_VT": (1_435, 1_515, 1_601, 1_774, 1_995),
    "BENNINGTON_COUNTY_VT": (1_275, 1_380, 1_578, 1_929, 1_986),
    "CALEDONIA_COUNTY_VT": (1_431, 1_501, 1_625, 1_657, 1_561),
    "CHITTENDEN_COUNTY_VT": (2_208, 2_034, 2_170, 2_513, 2_567),
    "ESSEX_COUNTY_VT": (1_026, 1_085, 1_169, 1_319, 1_351),
    "LAMOILLE_COUNTY_VT": (1_378, 1_439, 1_556, 1_719, 1_726),
    "ORANGE_COUNTY_VT": (1_352, 1_436, 1_511, 1_671, 1_727),
    "ORLEANS_COUNTY_VT": (1_222, 1_244, 1_318, 1_524, 1_578),
    "RUTLAND_COUNTY_VT": (1_378, 1_620, 1_825, 2_004, 1_942),
    "WASHINGTON_COUNTY_VT": (1_532, 1_551, 1_690, 1_975, 1_977),
    "WINDHAM_COUNTY_VT": (1_347, 1_477, 1_545, 1_785, 1_795),
    "WINDSOR_COUNTY_VT": (1_441, 1_490, 1_542, 1_731, 1_740),
}
STATEWIDE_COUNTIES = {"FRANKLIN_COUNTY_VT", "GRAND_ISLE_COUNTY_VT"}


def _base_amount(year, county, size):
    if size <= 4:
        return DEPARTMENT_CREDIT_AMOUNTS[year][county][size - 1]
    index = year - 2021
    rents = HUD_FOUR_BEDROOM_RENTS
    four_bedroom = (
        Fraction(sum(area[index] for area in rents.values()), len(rents))
        if county in STATEWIDE_COUNTIES
        else rents[county][index]
    )
    monthly_rent = four_bedroom * (1 + Fraction(15, 100) * (size - 4))
    return int(monthly_rent * 12 * Fraction(1, 10) + Fraction(1, 2))


def _limits(year, county, size):
    instant = f"{year}-01-01"
    full = LIMITS.thirty_percent.children[str(size)].children[county](instant)
    partial = LIMITS.fifty_percent.children[str(size)].children[county](instant)
    return int(full), int(partial)


def _reference_credit(amount, income, full, partial):
    """The rounded and capped credit, using exact phase-out arithmetic."""
    if income > partial:
        return 0
    if income <= full:
        return min(2_500, amount)
    phased_out = amount * Fraction(partial - income, partial - full)
    return min(2_500, int(phased_out + Fraction(1, 2)))


def _calculate(year, households, rent=12_000):
    """vt_renter_credit for single-person households given as
    (county, tax unit size, renter credit income)."""
    people, tax_units, spm_units, households_out = {}, {}, {}, {}
    for i, (county, size, income) in enumerate(households):
        people[f"person_{i}"] = {"age": {year: 40}, "rent": {year: rent}}
        tax_units[f"tax_unit_{i}"] = {
            "members": [f"person_{i}"],
            "tax_unit_size": {year: size},
            "vt_renter_credit_income": {year: income},
            "rent_is_shared_with_another_tax_unit": {year: False},
        }
        spm_units[f"spm_unit_{i}"] = {
            "members": [f"person_{i}"],
            "housing_assistance": {year: 0},
        }
        households_out[f"household_{i}"] = {
            "members": [f"person_{i}"],
            "state_code": {year: "VT"},
            "county": {year: county},
        }
    simulation = Simulation(
        situation={
            "people": people,
            "tax_units": tax_units,
            "spm_units": spm_units,
            "households": households_out,
        }
    )
    return np.asarray(simulation.calculate("vt_renter_credit", year))


def test_table_covers_every_county_size_and_year():
    assert sorted(DEPARTMENT_CREDIT_AMOUNTS) == list(YEARS)
    for year in YEARS:
        assert sorted(DEPARTMENT_CREDIT_AMOUNTS[year]) == COUNTIES
        assert len(COUNTIES) == 14
        # Franklin and Grand Isle share the state average.
        assert (
            DEPARTMENT_CREDIT_AMOUNTS[year]["FRANKLIN_COUNTY_VT"]
            == DEPARTMENT_CREDIT_AMOUNTS[year]["GRAND_ISLE_COUNTY_VT"]
        )


@pytest.mark.parametrize("year", YEARS)
def test_full_credit_matches_source_schedules(year):
    households = [(county, size, 0) for county in COUNTIES for size in SIZES]
    credits = _calculate(year, households)
    mismatches = [
        (county, size, credit, min(2_500, _base_amount(year, county, size)))
        for (county, size, _), credit in zip(households, credits)
        if credit != min(2_500, _base_amount(year, county, size))
    ]
    assert mismatches == []


def _incomes(full, partial):
    """Both limits, a dollar either side, and 19 incomes in between.

    The $37 offset varies the fractional phase-out amounts sampled by the grid.
    Explicit tie examples are covered in vt_renter_credit.yaml.
    """
    step = Fraction(partial - full, 20)
    inside = [int(full + k * step) + 37 for k in range(1, 20)]
    return [full - 1, full, full + 1, *inside, partial - 1, partial, partial + 1]


@pytest.mark.parametrize("year", YEARS)
def test_partial_credit_matches_source_schedules(year):
    households, expected = [], []
    for county in COUNTIES:
        for size in SIZES:
            amount = _base_amount(year, county, size)
            full, partial = _limits(year, county, size)
            for income in _incomes(full, partial):
                credit = _reference_credit(amount, income, full, partial)
                households.append((county, size, income))
                expected.append(credit)
    credits = _calculate(year, households)
    mismatches = [
        (household, credit, want)
        for household, credit, want in zip(households, credits, expected)
        if credit != want
    ]
    assert mismatches == []
    # The credit never rises with income for a given county and size.
    by_unit = {}
    for (county, size, income), credit in zip(households, credits):
        by_unit.setdefault((county, size), []).append((income, credit))
    for points in by_unit.values():
        amounts = [credit for _, credit in sorted(points)]
        assert all(a >= b for a, b in zip(amounts, amounts[1:]))


@hypothesis.settings(max_examples=20, deadline=None)
@hypothesis.given(
    year=st.sampled_from(list(YEARS)),
    draws=st.lists(
        st.tuples(
            st.sampled_from(COUNTIES),
            st.integers(min_value=1, max_value=8),
            st.floats(min_value=0, max_value=1.2),
        ),
        min_size=1,
        max_size=40,
    ),
)
def test_random_incomes_match_source_schedules(year, draws):
    households, expected = [], []
    for county, size, share in draws:
        full, partial = _limits(year, county, size)
        income = int(share * partial)
        credit = _reference_credit(
            _base_amount(year, county, size), income, full, partial
        )
        households.append((county, size, income))
        expected.append(credit)
    assert list(_calculate(year, households)) == expected


UNITS = st.lists(
    st.tuples(
        st.sampled_from(COUNTIES),
        st.integers(min_value=1, max_value=8),
        st.floats(min_value=0, max_value=1.2),
    ),
    min_size=1,
    max_size=40,
)


def _households(year, draws):
    return [
        (county, size, int(share * _limits(year, county, size)[1]))
        for county, size, share in draws
    ]


@hypothesis.settings(max_examples=10, deadline=None)
@hypothesis.given(year=st.sampled_from(list(YEARS)), draws=UNITS)
def test_a_household_that_pays_no_rent_gets_no_credit(year, draws):
    """32 V.S.A. 6066(b)(1) gives the credit to a claimant who rented."""
    assert not _calculate(year, _households(year, draws), rent=0).any()


@hypothesis.settings(max_examples=10, deadline=None)
@hypothesis.given(
    year=st.sampled_from(list(YEARS)),
    draws=UNITS,
    rent=st.integers(min_value=1, max_value=100_000),
)
def test_unsubsidized_credit_does_not_depend_on_rent_paid(year, draws, rent):
    """The unsubsidized credit is a share of fair market rent, not rent paid."""
    households = _households(year, draws)
    assert list(_calculate(year, households, rent=rent)) == list(
        _calculate(year, households)
    )
