from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    linked_child_count,
)


class wv_ccap_countable_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "West Virginia CCAP countable income"
    definition_period = MONTH
    unit = USD
    defined_for = StateCode.WV
    reference = "https://bfa.wv.gov/media/6766/download?inline#page=51"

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
        # Manual §5.2.5.11 retains a minor recipient's or spouse's earnings.
        recipient = (
            person("is_tax_unit_head_or_spouse", year)
            | (linked_child_count(person, year) > 0)
            | (person("own_children_in_household", year) > 0)
        )
        earned = (
            "employment_income",
            "self_employment_income",
            "farm_operations_income",
            "wv_ccap_practice_profit",
        )
        has_earnings = np.zeros(person.count, dtype=bool)
        income = np.zeros(person.count)
        for source in sources:
            amount = person(source, period)
            if source in earned:
                has_earnings |= amount != 0
                amount = where(minor & ~recipient, 0, amount)
            income += amount
        adjusted = spm_unit.any(~member | (minor & has_earnings))
        return where(adjusted, spm_unit.sum(where(member, income, 0)), original)
