"""Statutory amounts that grow with an index say so in their own files.

Each amount the law ties to an index declares that growth in its file's
uprating metadata (index, which date of it is read, what growth starts from,
rounding and a lower limit), or, where those four parts can't state the
statute, names a calculated parameter's function. Core then gives the values,
so a reform to an index reaches every amount that follows it.

Expected values come from the parameter files, from published amounts, from
arithmetic written here on the statutes, or from pins measured on policyengine-us
before the amounts moved out of Python (be17e291, 2026-12-18).

Cost: the module reads the shared system that ``policyengine_us.system``
builds, and derives four reformed systems from it (``derive_reform_system``,
about 3 s each): one with three index reforms, and one with a reform to the
payroll cap under each of no assumption, the 2025 Trustees assumption and the
2026 Trustees assumption. Each derived system is freed after its tests.
"""

from fractions import Fraction
from functools import lru_cache
from pathlib import Path

import pytest
import yaml
from policyengine_core.parameters.operations.get_parameter import get_parameter
from policyengine_core.reforms import Reform

from policyengine_us.reforms.ssa import (
    apply_trustees_2025_economic_assumptions,
    trustees_2026_economic_assumptions_reform,
)
from policyengine_us.system import system
from policyengine_us.tests.core._parameter_trees import (
    data_at,
    metadata_in_file,
    tree_from_data,
)
from policyengine_us.tools.current_law_payroll_cap import (
    add_current_law_payroll_cap_copies,
)

PARAMETERS = Path(__file__).parents[2] / "parameters"

NAWI = "gov.ssa.nawi"
CAP = "gov.irs.payroll.social_security.cap"
CAP_COPIES = (
    # Read by the owners' draw option and the Social Security history tool.
    "gov.contrib.ssa.owners_draw.current_law_cap",
    # Read by the employer payroll tax response.
    "gov.simulation.employer_payroll_tax_incidence.current_law_cap",
)
LAST_YEAR = 2100


def _wage_indexed(base_period, base_value, interval, limit=True):
    """The block of an amount that 42 U.S.C. 415(a)(1)(B), 430(b) or a rule
    like them indexes by the national average wage index of two years before."""
    block = {
        "index": {"parameter": NAWI, "read": {"years_before": 2}},
        "grow_from": {"base": {"period": base_period, "value": base_value}},
        "rounding": {"type": "nearest", "interval": interval},
    }
    if limit:
        block["limits"] = {"minimum": "previous_value"}
    return block


def _same_year(index, grow_from, interval, limit=None, rounding_type="nearest"):
    block = {
        "index": {"parameter": index, "read": {"years_before": 0}},
        "grow_from": grow_from,
        "rounding": {"type": rounding_type, "interval": interval},
    }
    if limit is not None:
        block["limits"] = {"minimum": limit}
    return block


def _vermont(base_value, interval=50):
    """32 V.S.A. 5811(21)(C)-(D) and 5822(b): the base amount plus its increase
    by the CPI change since 2017, rounded down to $50 ($25 for married filing
    separately)."""
    block = _same_year(
        VERMONT_CPI,
        {"base": {"period": 2018, "value": base_value}},
        interval,
        limit="base",
        rounding_type="downwards",
    )
    block["rounding"]["applies_to"] = "increase"
    return block


def _wisconsin(base_value, base_year):
    """Wis. Stat. 71.05(22)(dt) and 71.06(2e): the base amount times August
    CPI-U over the base year's August, to the nearest $10, never lower than
    the year before."""
    return _same_year(
        WISCONSIN_CPI,
        {"base": {"period": base_year + 1, "value": base_value}},
        10,
        limit="previous_value",
    )


def _home_equity(base_value):
    """42 U.S.C. 1396p(f)(1)(C): the 2005 amounts increased by CPI-U since
    September 2009, to the nearest $1,000."""
    return _same_year(
        SEPTEMBER_CPI,
        {"base": {"period": 2010, "value": base_value}},
        1_000,
        limit="base",
    )


def _september_resource_limit():
    """42 U.S.C. 1395w-114(a)(3)(E)(i) and 1396d(p)(1)(C): the year before's
    limit raised by the change in September CPI-U, to the nearest $10."""
    return _same_year(
        SEPTEMBER_CPI, "previous_rounded_value", 10, limit="previous_value"
    )


def _new_mexico_rebate():
    """NMSA 7-2-14(F): the 2021 table's amounts times September CPI-U over
    September 2021, rounded down to the dollar, never lower than the year
    before. The index's 2022 value is September 2021, and on 1 January 2022
    the 2021 table is the one in force."""
    return _same_year(
        SEPTEMBER_CPI,
        {"base": {"period": 2022}},
        1,
        limit="previous_value",
        rounding_type="downwards",
    )


VERMONT_CPI = "gov.states.vt.tax.income.cpi"
WISCONSIN_CPI = "gov.states.wi.tax.income.cpi"
SEPTEMBER_CPI = "gov.bls.cpi.cpi_u_nsa_september_spliced"
VERMONT = "gov/states/vt/tax/income"
WISCONSIN = "gov/states/wi/tax/income"
MICHIGAN = "gov/states/mi/tax/income/credits/homestead_property_tax"
MEDICARE = "gov/hhs/medicare"
HOME_EQUITY = "gov/hhs/medicaid/eligibility/long_term_care/home_equity"
NEW_MEXICO = "gov/states/nm/tax/income"
NEW_MEXICO_REBATE_TABLES = (
    "one_exemption",
    "two_exemptions",
    "three_exemptions",
    "four_exemptions",
    "five_exemptions",
    "six_exemptions",
)
NEW_MEXICO_CHILD_CREDIT = "gov.states.nm.tax.income.credits.ctc.amount"

# (file under parameters/, place of the parameter in the file, its block).
# A place is a tuple of keys: () for the file's own parameter or scale (a
# scale's block grows each bracket's amount, unless the bracket states its
# own), a breakdown key, or ("brackets", i, "threshold").
DECLARED_GROWTH = [
    ("gov/irs/payroll/social_security/cap.yaml", (), _wage_indexed(1994, 60_600, 300)),
    (
        "gov/ssa/social_security/wage_base.yaml",
        (),
        _wage_indexed(1994, 60_600, 300),
    ),
    (
        "gov/ssa/social_security/quarters_of_coverage_threshold.yaml",
        (),
        _wage_indexed(1978, 250, 10),
    ),
    (
        "gov/ssa/social_security/earnings_test/exempt_amount_under_fra.yaml",
        (),
        _wage_indexed(1994, 8_040, 120),
    ),
    (
        "gov/ssa/social_security/earnings_test/exempt_amount_year_of_fra.yaml",
        (),
        _wage_indexed(2002, 30_000, 120),
    ),
    (
        "gov/ssa/social_security/pia/formula_factors.yaml",
        ("brackets", 1, "threshold"),
        _wage_indexed(1979, 180, 1, limit=False),
    ),
    (
        "gov/ssa/social_security/pia/formula_factors.yaml",
        ("brackets", 2, "threshold"),
        _wage_indexed(1979, 1_085, 1, limit=False),
    ),
    ("gov/ssa/sga/non_blind.yaml", (), _wage_indexed(2000, 700, 10)),
    ("gov/ssa/sga/blind.yaml", (), _wage_indexed(1994, 930, 10)),
    *(
        (
            f"{MICHIGAN}/{name}.yaml",
            (),
            _same_year("gov.hhs.fpg_uprating", "previous_rounded_value", 100),
        )
        for name in ("property_value_limit", "reduction/start", "cap")
    ),
    (
        f"{MEDICARE}/part_a/full_premium.yaml",
        (),
        _same_year(
            "calibration.gov.hhs.cms.medicare_part_a_premium_per_enrollee",
            "previous_value",
            1,
        ),
    ),
    (
        f"{MEDICARE}/part_a/deductible.yaml",
        (),
        _same_year(
            "calibration.gov.hhs.cms.medicare_part_a_deductible",
            "previous_value",
            4,
        ),
    ),
    (f"{VERMONT}/deductions/standard/additional.yaml", (), _vermont(1_000)),
    (f"{VERMONT}/exemption/personal.yaml", (), _vermont(4_150)),
    *(
        (f"{VERMONT}/deductions/standard/base.yaml", (status,), _vermont(base))
        for status, base in (
            ("SINGLE", 6_000),
            ("SEPARATE", 6_000),
            ("HEAD_OF_HOUSEHOLD", 9_000),
            ("JOINT", 12_000),
            ("SURVIVING_SPOUSE", 12_000),
        )
    ),
    *(
        (
            f"{VERMONT}/rates/{status}.yaml",
            ("brackets", bracket, "threshold"),
            _vermont(base, 25 if status == "separate" else 50),
        )
        for status, bases in (
            ("single", (38_700, 93_700, 195_450)),
            ("head_of_household", (51_850, 133_850, 216_700)),
            ("joint", (64_600, 156_150, 237_950)),
            ("surviving_spouse", (64_600, 156_150, 237_950)),
            ("separate", (32_300, 78_075, 118_975)),
        )
        for bracket, base in enumerate(bases, start=1)
    ),
    *(
        (f"{WISCONSIN}/deductions/standard/max.yaml", (status,), _wisconsin(*base))
        for status, base in (
            ("SINGLE", (7_200, 1999)),
            ("JOINT", (19_010, 2015)),
            ("SURVIVING_SPOUSE", (9_300, 1999)),
            ("SEPARATE", (9_030, 2015)),
            ("HEAD_OF_HOUSEHOLD", (9_300, 1999)),
        )
    ),
    *(
        (
            f"{WISCONSIN}/deductions/standard/phase_out/{status}.yaml",
            ("brackets", 1, "threshold"),
            _wisconsin(*base),
        )
        for status, base in (
            ("single", (10_380, 1999)),
            ("head_of_household", (10_380, 1999)),
            ("joint", (21_360, 2015)),
            ("separate", (10_140, 2015)),
        )
    ),
    *(
        (
            f"{WISCONSIN}/rates/{status}.yaml",
            ("brackets", bracket, "threshold"),
            _wisconsin(base, 2024),
        )
        for status, bases in (
            ("single", (14_680, 50_480, 323_290)),
            ("head_of_household", (14_680, 50_480, 323_290)),
            ("joint", (19_580, 67_300, 431_060)),
            ("separate", (9_790, 33_650, 215_530)),
        )
        for bracket, base in enumerate(bases, start=1)
    ),
    (f"{HOME_EQUITY}/minimum_limit.yaml", (), _home_equity(500_000)),
    (f"{HOME_EQUITY}/agricultural_limit.yaml", (), _home_equity(750_000)),
    *(
        (
            f"{prefix}/{size}.yaml",
            (),
            _september_resource_limit(),
        )
        for prefix in (
            f"{MEDICARE}/part_d/low_income_subsidy/eligibility/resources/limit",
            f"{MEDICARE}/savings_programs/eligibility/asset",
        )
        for size in ("individual", "couple")
    ),
    *(
        (
            f"{NEW_MEXICO}/rebates/low_income/amount/{table}.yaml",
            (),
            _new_mexico_rebate(),
        )
        for table in NEW_MEXICO_REBATE_TABLES
    ),
]


def _declared_id(row):
    file, place, _ = row
    return "/".join((file.removesuffix(".yaml"), *map(str, place)))


class _DatesAsText(yaml.SafeLoader):
    """Reads dates as text: a file may date a value 0000-01-01, which no
    calendar has."""


_DatesAsText.yaml_implicit_resolvers = {
    first: [
        (tag, pattern)
        for tag, pattern in resolvers
        if tag != "tag:yaml.org,2002:timestamp"
    ]
    for first, resolvers in yaml.SafeLoader.yaml_implicit_resolvers.items()
}


def _block_in_file(file, place):
    data = yaml.load((PARAMETERS / file).read_text(), Loader=_DatesAsText)
    for key in place:
        data = data[key]
    return data["metadata"]["uprating"]


@pytest.mark.parametrize(
    "file, place, block",
    DECLARED_GROWTH,
    ids=[_declared_id(row) for row in DECLARED_GROWTH],
)
def test_statutory_amounts_declare_their_growth(file, place, block):
    assert _block_in_file(file, place) == block


def _value(tree, path, year):
    return get_parameter(tree, path)(f"{year}-01-01")


def _last_law_year(path):
    return max(
        int(entry.instant_str[:4])
        for entry in get_parameter(system.parameters, path).values_list
        if entry.source.name == "LAW"
    )


# (path, the multiple each grown value is of, after taking away the base; the
# base; whether a value may fall below the year before's).
ROUNDING = [
    (CAP, 300, 0, False),
    ("gov.ssa.social_security.wage_base", 300, 0, False),
    ("gov.ssa.social_security.quarters_of_coverage_threshold", 10, 0, False),
    ("gov.ssa.social_security.earnings_test.exempt_amount_under_fra", 120, 0, False),
    ("gov.ssa.social_security.earnings_test.exempt_amount_year_of_fra", 120, 0, False),
    ("gov.ssa.social_security.pia.formula_factors[1].threshold", 1, 0, True),
    ("gov.ssa.social_security.pia.formula_factors[2].threshold", 1, 0, True),
    ("gov.ssa.sga.non_blind", 10, 0, False),
    ("gov.ssa.sga.blind", 10, 0, False),
    ("gov.hhs.medicare.part_a.full_premium", 1, 0, True),
    ("gov.hhs.medicare.part_a.deductible", 4, 0, True),
    ("gov.states.mi.tax.income.credits.homestead_property_tax.cap", 100, 0, True),
    ("gov.states.vt.tax.income.exemption.personal", 50, 4_150, False),
    ("gov.states.vt.tax.income.rates.separate[1].threshold", 25, 32_300, False),
    ("gov.states.wi.tax.income.deductions.standard.max.JOINT", 10, 0, False),
    (
        "gov.hhs.medicaid.eligibility.long_term_care.home_equity.minimum_limit",
        1_000,
        0,
        False,
    ),
    (
        "gov.hhs.medicare.part_d.low_income_subsidy.eligibility.resources.limit.couple",
        10,
        0,
        False,
    ),
    (
        "gov.states.nm.tax.income.rebates.low_income.amount.two_exemptions[1].amount",
        1,
        0,
        False,
    ),
    (f"{NEW_MEXICO_CHILD_CREDIT}[0].amount", 1, 0, False),
]


@pytest.mark.parametrize(
    "path, interval, base, may_fall", ROUNDING, ids=[row[0] for row in ROUNDING]
)
def test_grown_amounts_follow_the_statutes_rounding(path, interval, base, may_fall):
    first = _last_law_year(path) + 1
    previous = _value(system.parameters, path, first - 1)
    for year in range(first, LAST_YEAR + 1):
        value = _value(system.parameters, path, year)
        assert (value - base) % interval == 0, year
        assert may_fall or value >= previous, year
        previous = value


PUBLISHED = [
    (CAP, 2026, 184_500),
    (CAP, 2027, 192_300),
    ("gov.ssa.social_security.wage_base", 2026, 184_500),
    # SSA's 2027 fact sheet: the contribution and benefit base is the cap.
    ("gov.ssa.social_security.wage_base", 2027, 192_300),
    ("gov.ssa.social_security.quarters_of_coverage_threshold", 2026, 1_890),
    ("gov.ssa.social_security.earnings_test.exempt_amount_under_fra", 2026, 24_480),
    ("gov.ssa.sga.non_blind", 2027, 1_770),
    ("gov.hhs.medicare.part_a.full_premium", 2027, 597),
    ("gov.hhs.medicare.part_a.deductible", 2027, 1_776),
    ("gov.states.wi.tax.income.rates.joint[1].threshold", 2026, 20_150),
    (
        "gov.hhs.medicare.savings_programs.eligibility.asset.individual",
        2027,
        10_320,
    ),
    # FYI-109, the 2026 tables: $0 to $1,000 of modified gross income with one
    # exemption, and the child credit with AGI under $25,000.
    (
        "gov.states.nm.tax.income.rebates.low_income.amount.one_exemption[0].amount",
        2026,
        230,
    ),
    (f"{NEW_MEXICO_CHILD_CREDIT}[0].amount", 2026, 656),
]


@pytest.mark.parametrize(
    "path, year, amount", PUBLISHED, ids=[f"{row[0]}-{row[1]}" for row in PUBLISHED]
)
def test_published_amounts_stay(path, year, amount):
    assert _value(system.parameters, path, year) == amount


NEW_MEXICO_CHILD_CREDIT_LAST_YEAR = 2031


def test_new_mexico_child_credit_amounts_are_calculated():
    """NMSA 7-2-18.34(D) adjusts the child credit for tax years up to 2031,
    which an uprating block can't state: it has no last year. So each
    bracket's amount names a calculated parameter's function, and the amounts
    stay at 2031's from then on."""
    file = PARAMETERS / f"{NEW_MEXICO}/credits/ctc/amount.yaml"
    brackets = yaml.load(file.read_text(), Loader=_DatesAsText)["brackets"]
    scale = get_parameter(system.parameters, NEW_MEXICO_CHILD_CREDIT)
    assert len(brackets) == len(scale.brackets) == 7
    for bracket, built in zip(brackets, scale.brackets):
        assert bracket["amount"]["metadata"]["calculated"] == {
            "function": "policyengine_us.parameter_calculations.states:"
            "new_mexico_child_credit_amount",
            "inputs": [SEPTEMBER_CPI],
        }
        last = built.amount(f"{NEW_MEXICO_CHILD_CREDIT_LAST_YEAR}-01-01")
        assert last > built.amount("2026-01-01")
        for year in range(NEW_MEXICO_CHILD_CREDIT_LAST_YEAR + 1, LAST_YEAR + 1):
            assert built.amount(f"{year}-01-01") == last, year


def _one_percent_more_a_year(path, first_year=2027):
    """A reform that raises an index by 1% a year, compounded, from
    ``first_year`` to the index's last dated year. The last year's value has
    no end date, so the years after it read it too, as they read the law's
    last value."""
    last_year = max(
        int(entry.instant_str[:4])
        for entry in get_parameter(system.parameters, path).values_list
    )
    changes = {}
    for year in range(first_year, last_year + 1):
        value = _value(system.parameters, path, year)
        factor = 1.01 ** (year - first_year + 1)
        end = "onward" if year == last_year else f"{year}-12-31"
        changes[f"{year}-01-01.{end}"] = value * factor
    return changes


INDEX_REFORMS = [
    # The national average wage index, which the payroll cap follows.
    (NAWI, CAP, 2035),
    # CBO's CPI-U for the 12 months ending August, which the IRMAA thresholds
    # follow once no month of the window is published.
    (
        "gov.bls.cpi.tax_year_projection.cpi_u",
        "gov.hhs.medicare.part_b.irmaa.single[1].threshold",
        2035,
    ),
    # CMS's private health insurance premium per enrollee, which the ACA
    # applicable percentages follow.
    (
        "calibration.gov.hhs.cms.phi_excluding_medigap_per_enrollee",
        "gov.aca.required_contribution_percentage.initial",
        2035,
    ),
    # Indexes that a copy of a policy amount grows from, in a calculation's
    # `arguments`: the full Part A premium's, for the reduced premium; the
    # September CPI-U's, for the 2027 home equity limit; the poverty
    # guidelines', for Michigan's household resources limit; and Wisconsin's
    # CPI, for its head of household phase-out crossover.
    (
        "calibration.gov.hhs.cms.medicare_part_a_premium_per_enrollee",
        "gov.hhs.medicare.part_a.reduced_premium",
        2035,
    ),
    (
        "gov.bls.cpi.cpi_u_nsa_september_spliced",
        "gov.hhs.medicaid.eligibility.long_term_care.home_equity.limit",
        2027,
    ),
    (
        "gov.hhs.fpg_uprating",
        "gov.states.mi.tax.income.credits.homestead_property_tax"
        ".household_resources_limit",
        2035,
    ),
    (
        "gov.states.wi.tax.income.cpi",
        "gov.states.wi.tax.income.deductions.standard.phase_out"
        ".head_of_household[2].threshold",
        2035,
    ),
]


@pytest.fixture(scope="module", autouse=True)
def _free_derived_systems():
    yield
    _index_reform_system.cache_clear()


@lru_cache(maxsize=1)
def _index_reform_system():
    changes = {index: _one_percent_more_a_year(index) for index, _, _ in INDEX_REFORMS}
    return system.derive_reform_system(Reform.from_dict(changes, country_id="us"))


@pytest.mark.parametrize(
    "index, amount, year", INDEX_REFORMS, ids=[row[1] for row in INDEX_REFORMS]
)
def test_index_reforms_reach_statutory_amounts(index, amount, year):
    reformed = _index_reform_system().parameters
    assert _value(reformed, index, year) > _value(system.parameters, index, year)
    before = _value(system.parameters, amount, year)
    after = _value(reformed, amount, year)
    if isinstance(before, (list, tuple)):
        assert all(new >= old for new, old in zip(after, before))
        assert list(after) != list(before)
    else:
        assert after > before


def _statutory_cap(tree):
    """42 U.S.C. 430(b) on the run's own wage index: the 1994 base of $60,600
    times NAWI two years before over NAWI 1992, to the nearest $300 with
    halves up, and never below the year before. The published amounts stand
    through 2027."""
    law = get_parameter(system.parameters, CAP)
    caps = {year: law(f"{year}-01-01") for year in range(1937, 2028)}
    nawi_1992 = Fraction(repr(_value(tree, NAWI, 1992)))
    for year in range(2028, LAST_YEAR + 1):
        nawi = Fraction(repr(_value(tree, NAWI, year - 2)))
        units = 60_600 * nawi / nawi_1992 / 300
        rounded = int(units + Fraction(1, 2)) * 300
        caps[year] = max(caps[year - 1], rounded)
    return caps


CAP_POLICY = Reform.from_dict(
    {CAP: {"2027-01-01.2100-12-31": 10_000_000}}, country_id="us"
)


class trustees_2025_economic_assumptions_reform(Reform):
    """The 2025 Trustees' wage and income paths, which policyengine-us
    applies through ``apply_trustees_2025_economic_assumptions``."""

    def apply(self):
        def modify_parameters(parameters):
            apply_trustees_2025_economic_assumptions(parameters)
            return parameters

        self.modify_parameters(modify_parameters)


# The 2060 cap each run's copies hold (policyengine-us be17e291, 2026-12-18).
RUNS = {
    "no assumption": (None, 558_600),
    "2025 Trustees": (trustees_2025_economic_assumptions_reform, 607_500),
    "2026 Trustees": (trustees_2026_economic_assumptions_reform, 654_900),
}


@pytest.mark.parametrize("run", RUNS)
def test_ceilings_in_each_run(run):
    """The ceilings the employer payroll tax response and the owners' draw
    option read are the run's current-law cap: the law's cap grown on the
    run's wage index. A policy that changes the cap moves neither."""
    assumption, pin_2060 = RUNS[run]
    for copy in CAP_COPIES:
        for year in range(1937, LAST_YEAR + 1):
            if assumption is None:
                assert _value(system.parameters, copy, year) == _value(
                    system.parameters, CAP, year
                ), (copy, year)
    reform = CAP_POLICY if assumption is None else (assumption, CAP_POLICY)
    tree = system.derive_reform_system(reform).parameters
    assert _value(tree, CAP, 2030) == 10_000_000
    expected = _statutory_cap(tree)
    for copy in CAP_COPIES:
        for year in range(1937, LAST_YEAR + 1):
            assert _value(tree, copy, year) == expected[year], (copy, year)
        assert _value(tree, copy, 2060) == pin_2060


def test_a_change_to_the_caps_growth_block_leaves_the_copies():
    """Each copy has its own growth block, so a change made in place to the
    cap's block after the copies are made keeps the copies on current law."""
    tree = tree_from_data(
        data_at(
            {
                CAP: {
                    "values": {"1994-01-01": 60_600},
                    "metadata": metadata_in_file(
                        "gov/irs/payroll/social_security/cap.yaml"
                    ),
                },
                "gov.contrib.ssa.owners_draw.placeholder": {
                    "values": {"2000-01-01": 0}
                },
                "gov.simulation.employer_payroll_tax_incidence.placeholder": {
                    "values": {"2000-01-01": 0}
                },
            }
        )
    )
    add_current_law_payroll_cap_copies(tree)
    get_parameter(tree, CAP).metadata["uprating"]["index"]["parameter"] = "other"
    for copy in CAP_COPIES:
        uprating = get_parameter(tree, copy).metadata["uprating"]
        assert uprating["index"]["parameter"] == "gov.ssa.nawi", copy
