from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    linked_child_count,
)

# Manual §5.2.5.11 excludes these earnings for most children under 18.
EARNED_SOURCES = (
    "employment_income",
    "self_employment_income",
    "farm_operations_income",
    "wv_ccap_practice_profit",
)


def counts_only_profit(source, period):
    # Until December 1, 2026, the October 1, 2024 edition applied. Sections
    # 5.2.2 and 5.2.3 only define net income as receipts minus expenses.
    # The December edition's §4.3.7 counts a loss as zero.
    return period.start >= (2026, 12, 1) and source in (
        "self_employment_income",
        "farm_operations_income",
    )


def has_excluded_earnings(person, year):
    """Children under 18 who are neither the recipient nor the recipient's spouse."""
    recipient = (
        person("is_tax_unit_head_or_spouse", year)
        | (linked_child_count(person, year) > 0)
        | (person("own_children_in_household", year) > 0)
    )
    return (person("age", year) < 18) & ~recipient


class wv_ccap_countable_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "West Virginia CCAP countable income"
    definition_period = MONTH
    unit = USD
    defined_for = StateCode.WV
    # PDF pages 43, 51
    reference = "https://bfa.wv.gov/media/6766/download?inline#page=43"

    def formula(spm_unit, period, parameters):
        sources = parameters(
            period
        ).gov.states.wv.dhhr.ccap.income.countable_income.sources
        original = add(spm_unit, period, sources)
        if period.start < (2024, 10, 1):
            return original

        person = spm_unit.members
        year = period.this_year
        member = person("wv_ccap_family_member", period)
        minor = person("age", year) < 18
        excluded = has_excluded_earnings(person, year)
        has_earnings = np.zeros(person.count, dtype=bool)
        has_loss = np.zeros(person.count, dtype=bool)
        income = np.zeros(person.count)
        for source in sources:
            amount = person(source, period)
            if counts_only_profit(source, period):
                has_loss |= amount < 0
                amount = max_(amount, 0)
            if source in EARNED_SOURCES:
                has_earnings |= amount != 0
                amount = where(excluded, 0, amount)
            income += amount
        adjusted = spm_unit.any(~member | (minor & has_earnings) | has_loss)
        return where(adjusted, spm_unit.sum(where(member, income, 0)), original)
