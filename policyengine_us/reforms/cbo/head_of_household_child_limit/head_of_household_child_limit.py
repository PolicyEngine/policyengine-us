from policyengine_us.model_api import *
from policyengine_core.periods import period as period_
from policyengine_us.variables.household.demographic.tax_unit.head_of_household_eligible import (
    head_of_household_eligible as baseline_head_of_household_eligible,
)


def create_head_of_household_child_limit() -> Reform:
    class head_of_household_eligible(Variable):
        value_type = bool
        entity = TaxUnit
        definition_period = YEAR
        label = "Qualifies for head of household filing status"
        reference = (
            "https://www.law.cornell.edu/uscode/text/26/2#b",
            "https://www.cbo.gov/system/files/2026-12/62259-budget-options.pdf#page=57",
        )

        def formula(tax_unit, period, parameters):
            p = parameters(period).gov.contrib.cbo.head_of_household_child_limit
            if not p.in_effect:
                return baseline_head_of_household_eligible.formula(
                    tax_unit, period, parameters
                )
            # CBO Option 39, alternative 2: the only qualifying person is a
            # qualifying child under the age limit who lived with the filer
            # for more than half the year. Disabled dependents and qualifying
            # relatives no longer qualify on their own.
            person = tax_unit.members
            age = person("age", period)
            qualifying_child = (
                person("is_qualifying_child_dependent", period)
                & (age < p.age_limit)
                & person("eitc_child_lived_with_taxpayer_more_than_half_year", period)
            )
            has_qualifying_child = tax_unit.any(qualifying_child)
            married = tax_unit("tax_unit_married", period)
            is_head_or_spouse = person("is_tax_unit_head_or_spouse", period)
            is_separated = tax_unit.any(
                is_head_or_spouse & person("is_separated", period)
            )
            lived_apart = tax_unit("eitc_spouses_lived_apart_last_six_months", period)
            surviving_spouse = tax_unit("surviving_spouse_eligible", period)
            unmarried = ~married & ~is_separated
            # As in the baseline, IRC 7703(b) treats a separated filer as
            # unmarried only on a separate return with the spouse living apart
            # for the last six months.
            considered_unmarried = is_separated & ~married & lived_apart
            return (
                has_qualifying_child
                & (unmarried | considered_unmarried)
                & ~surviving_spouse
            )

    class reform(Reform):
        def apply(self):
            self.update_variable(head_of_household_eligible)

    return reform


def create_head_of_household_child_limit_reform(
    parameters, period, bypass: bool = False
):
    if bypass:
        return create_head_of_household_child_limit()

    p = parameters.gov.contrib.cbo.head_of_household_child_limit
    current_period = period_(period)

    for _ in range(STRUCTURAL_REFORM_CHECK_YEARS):
        if p(current_period).in_effect:
            return create_head_of_household_child_limit()
        current_period = current_period.offset(1, "year")

    return None


head_of_household_child_limit = create_head_of_household_child_limit_reform(
    None, None, bypass=True
)
