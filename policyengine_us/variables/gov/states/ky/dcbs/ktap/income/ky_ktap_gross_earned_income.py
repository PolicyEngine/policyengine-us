from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.tanf.cash.income._clear_case import (
    PARENT_AGE_GAP,
)
from policyengine_us.variables.gov.hhs.tanf.cash.income._farm_and_partnership_profit import (
    farm_and_partnership_profit,
)
from policyengine_us.variables.gov.states.de.dss.poc.de_poc_countable_income import (
    reported,
)


def is_clear_member(person, year):
    """Count income for minors, the head and the spouse in a clear case.

    Everyone else keeps the earlier result, including the whole household
    when a grown child could have been classified as the spouse.
    """
    age = person("age", year)
    head = person("is_tax_unit_head", year)
    spouse = person("is_tax_unit_spouse", year)
    home = person.spm_unit
    head_age = home.max(where(head, age, 0))
    possible_child = spouse & (age <= head_age - PARENT_AGE_GAP)
    return ((age < 18) | head | spouse) & ~home.any(possible_child)


class ky_ktap_gross_earned_income(Variable):
    value_type = float
    entity = Person
    label = "Kentucky K-TAP monthly earnings after gross income exclusions"
    unit = USD
    definition_period = MONTH
    reference = (
        # PDF pages 151, 155
        "https://www.chfs.ky.gov/agencies/dcbs/dfs/Documents/OMVOLIII.pdf#page=151",
        # PDF pages 8, 13-14
        "https://apps.legislature.ky.gov/law/kar/downloads/docs/13744/document.engrossed.pdf#page=8",
        # PDF pages 8, 13-14
        "https://apps.legislature.ky.gov/law/kar/downloads/docs/10142/document.engrossed.pdf#page=8",
    )
    defined_for = StateCode.KY

    def formula(person, period, parameters):
        age = person("age_in_month", period)
        attends_school = person("ky_ktap_attends_school", period)
        graduate = person("ky_ktap_has_high_school_diploma", period)
        member = person("ky_ktap_benefit_group_member", period)
        p = parameters(period).gov
        deductions = p.states.ky.dcbs.ktap.income.deductions
        graduate_age_limit = p.states.ky.dcbs.ktap.eligibility.graduate_age_limit
        excluded = ((age < deductions.student_earnings_age_limit) & attends_school) | (
            (age < graduate_age_limit) & graduate
        )
        earnings = gross_without_losses(
            person,
            period,
            "earned",
            p.hhs.tanf.cash.income.sources,
            (
                "self_employment_income_before_lsr",
                "sstb_self_employment_income_before_lsr",
            ),
        )
        # MS 2770, revised September 1, 2021: farming is self-employment.
        if period.start >= (2021, 9, 1):
            profit = farm_and_partnership_profit(person, period.this_year)
            if np.any(profit > 0):
                entered = reported(person, "tanf_gross_earned_income", period) & (
                    person("tanf_gross_earned_income", period) > 0
                )
                profit = where(
                    is_clear_member(person, period.this_year) & ~entered, profit, 0
                )
                earnings = earnings + profit / MONTHS_IN_YEAR
        # The TANF input is a monthly estimate. Round before adding members' earnings.
        return where(member & ~excluded, np.floor(earnings + 0.5), 0)


def stored_cents(amount):
    """Recover cents only when they round-trip through the stored precision."""
    scaled = amount.astype(np.float64) * 100
    cents = np.rint(scaled)
    return where((cents / 100).astype(amount.dtype) == amount, cents, scaled)


def gross_without_losses(person, period, kind, sources, businesses):
    """MS 2773 B.3 bars offsetting other sources with a business loss."""
    # Before the federal lists start, a supplied total can still be used.
    name = f"tanf_gross_{kind}_income"
    if kind not in sources:
        total = person(name, period)
        for business in businesses:
            total = total - min_(person(business, period), 0)
        return total

    gross = np.zeros(person.count, dtype=np.float64)
    losses = np.zeros_like(gross)
    for source in sources[kind]:
        amount = stored_cents(person(source, period.this_year))
        if source in businesses:
            losses += min_(amount, 0)
            amount = max_(amount, 0)
        gross += amount

    # An override for one person suppresses Core's sum for the whole array.
    # Compare annual cents after restoring the monthly entry's own cents.
    entered = reported(person, name, period)
    if entered.any():
        monthly = person(name, period)
        total = stored_cents(monthly) * MONTHS_IN_YEAR
        # Annual entries can split into fractional monthly cents. Compare
        # that split at the precision in which Core stored the monthly share.
        split = (gross / (100 * MONTHS_IN_YEAR)).astype(monthly.dtype)
        matches = (total == gross) | (monthly == split)
        # A matching gross already omits losses. Net or ambiguous entries
        # retain the add-back. Enter sources alone to avoid ambiguity.
        gross = where(entered & ~matches, total - losses, gross)
    return gross / (100 * MONTHS_IN_YEAR)
