from policyengine_us.model_api import *
from policyengine_us.tools.sc_oss_inputs import oss_income_input, oss_monthly_income
from policyengine_us.variables.gov.ssa.ssi.eligibility.income._apply_ssi_exclusions import (
    _apply_ssi_exclusions_monthly,
)

# Section 103.10 counts this income, but the model's SSI income leaves it out.
# Parts stand beside their totals: once another resident enters a total,
# Core stores zero as the total of everybody else.
OWN_SOURCES = (
    "farm_operations_income",
    "partnership_self_employment_net_earnings",
    "us_govt_interest_person",
    "interest_income",
    "taxable_interest_income",
    "tax_exempt_interest_income",
    "dividend_income",
    "ordinary_dividend_income",
    "qualified_dividend_income",
    "non_qualified_dividend_income",
)


def _has_any(person, year, sources):
    return np.any([person(source, year) > 0 for source in sources], axis=0)


def _spouse_only_share(person, period, parameters, earned, unearned):
    """Identify a reported federal half attributable solely to the spouse."""
    annual = oss_income_input(
        person, "ssi_countable_income", period.this_year, parameters
    )
    monthly = oss_income_input(
        person, "ssi_countable_income_monthly", period, parameters
    )
    if annual is None and monthly is None:
        return np.zeros(person.count, dtype=bool)

    # Zero also stands for a missing report. A supplied monthly zero replaces
    # that person's annual entry, even when another resident reports income.
    def cents(amount):
        return np.rint(np.asarray(amount, dtype=np.float64) * 100)

    reported = np.zeros(person.count, dtype=np.float64)
    if annual is not None:
        value, supplied = annual
        reported = where(supplied, cents(value) / MONTHS_IN_YEAR, reported)
    if monthly is not None:
        value, supplied = monthly
        reported = where(supplied, cents(value), reported)

    year = period.this_year
    # Wages by month decide their own months, so read the yearly wages only
    # when their total is zero.
    own_source = _has_any(person, year, OWN_SOURCES) | (
        (person("ssi_earned_income", year) == 0)
        & _has_any(person, year, parameters(period).gov.ssa.ssi.income.sources.earned)
    )

    spouse = person("ssi_co_resident_spouse_index", year)
    partner = np.maximum(spouse, 0)
    in_care = person("is_in_residential_care_facility", period)
    # MPPM 403.05 budgets spouses separately. Check the federal split
    # against the owner's sources before treating a report as their share.
    student = person("ssi_blind_or_disabled_working_student_exclusion_monthly", period)
    countable = _apply_ssi_exclusions_monthly(
        max_(cents(earned) - cents(student), 0) / 100,
        cents(unearned) / 100,
        parameters,
        period,
    )
    return (
        (spouse >= 0)
        & in_care
        & in_care[partner]
        & person("ssi_couple_computation_applies", period)
        & (earned == 0)
        & (unearned == 0)
        & ~own_source
        & ((earned[partner] > 0) | (unearned[partner] > 0))
        & (reported > 0)
        & (reported == reported[partner])
        & np.isclose(2 * reported, countable[partner] * 100, rtol=0, atol=1e-7)
    )


class sc_ssi_state_supplement_pna(Variable):
    value_type = float
    entity = Person
    definition_period = MONTH
    label = "South Carolina SSI State Supplement personal needs allowance"
    unit = USD
    reference = (
        "https://www.scstatehouse.gov/coderegs/Chapter%20126.pdf#page=28",
        "https://www.scstatehouse.gov/coderegs/Chapter%20126.pdf#page=29",
        "https://img1.scdhhs.gov/mppm/SCMPPM/Section_100.docx",
        "https://www.scdhhs.gov/sites/dhhs/files/%282022-12-22%29%20Rate%20Information%20-%20OSS%20Payment%20Rates%20-%20Medicaid%20Bulletin%20%281%29.pdf",
        "https://www.scdhhs.gov/communications/social-security-and-supplemental-security-income-cost-living-adjustment-increases-0",
    )
    defined_for = "sc_ssi_state_supplement_eligible"

    def formula(person, period, parameters):
        p = parameters(
            period
        ).gov.states.sc.scdhhs.ssi_state_supplement.personal_needs_allowance
        ssi_only = person("sc_ssi_state_supplement_countable_income", period) == 0
        return where(ssi_only, p.ssi_only, p.other_income)

    def formula_2023_01_01(person, period, parameters):
        p = parameters(
            period
        ).gov.states.sc.scdhhs.ssi_state_supplement.personal_needs_allowance
        # Manual section 103.10: the higher amount goes to a resident who
        # "receives any income from other sources", before SSI's disregards.
        countable = person("sc_ssi_state_supplement_countable_income", period) != 0

        earned, unearned = oss_monthly_income(person, period, parameters)
        share = _spouse_only_share(person, period, parameters, earned, unearned)
        has_other_income = (earned > 0) | (unearned > 0) | (countable & ~share)
        return where(has_other_income, p.other_income, p.ssi_only)
