from policyengine_us.model_api import *
from policyengine_core.periods import period as period_
from policyengine_us.variables.household.demographic.tax_unit.head_of_household_eligible import (
    head_of_household_eligible as baseline_head_of_household_eligible,
)
from policyengine_us.variables.household.demographic.tax_unit.filing_status import (
    FilingStatus,
    filing_status as baseline_filing_status,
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

    class filing_status(Variable):
        value_type = Enum
        entity = TaxUnit
        possible_values = FilingStatus
        default_value = FilingStatus.SINGLE
        definition_period = YEAR
        label = "Filing status for the tax unit"
        reference = (
            "https://www.law.cornell.edu/uscode/text/26/2#c",
            "https://www.law.cornell.edu/uscode/text/26/7703#b",
            "https://www.cbo.gov/system/files/2026-12/62259-budget-options.pdf#page=57",
        )

        def formula(tax_unit, period, parameters):
            p = parameters(period).gov.contrib.cbo.head_of_household_child_limit
            if not p.in_effect:
                return baseline_filing_status.formula(tax_unit, period, parameters)
            person = tax_unit.members
            married = tax_unit("tax_unit_married", period)
            is_head_or_spouse = person("is_tax_unit_head_or_spouse", period)
            is_separated = tax_unit.any(
                is_head_or_spouse & person("is_separated", period)
            )
            # IRC 7703(b) does not treat a separated filer as married when a
            # child lives in the filer's home for more than half the year and
            # the spouse is absent for the last six months. IRC 2(c) carries
            # that rule over, so such a filer who loses head of household
            # status under this reform files as single, not separately.
            # The child test is is_qualifying_child_dependent, an age-only
            # test (under 19, or a student under 24), so a separated filer
            # living only with a disabled adult child still files separately,
            # as in baseline.
            resident_child = person("is_qualifying_child_dependent", period) & person(
                "eitc_child_lived_with_taxpayer_more_than_half_year", period
            )
            lived_apart = tax_unit("eitc_spouses_lived_apart_last_six_months", period)
            considered_unmarried = (
                is_separated & ~married & lived_apart & tax_unit.any(resident_child)
            )
            return select(
                [
                    married,
                    tax_unit("surviving_spouse_eligible", period),
                    tax_unit("head_of_household_eligible", period),
                    is_separated & ~considered_unmarried,
                ],
                [
                    FilingStatus.JOINT,
                    FilingStatus.SURVIVING_SPOUSE,
                    FilingStatus.HEAD_OF_HOUSEHOLD,
                    FilingStatus.SEPARATE,
                ],
                default=FilingStatus.SINGLE,
            )

    class reform(Reform):
        def apply(self):
            self.update_variable(head_of_household_eligible)
            self.update_variable(filing_status)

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
