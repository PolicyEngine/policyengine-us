from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ri.dhs.works.income._dependent_child import (
    meets_dependent_child_age_test,
)


class ri_works_dependent_care_deduction(Variable):
    value_type = float
    entity = SPMUnit
    label = "Rhode Island Works dependent care deduction"
    unit = USD
    definition_period = MONTH
    reference = (
        # PDF pages 108-109
        "https://risos-apa-production-public.s3.amazonaws.com/DHS/REG_13277_20250226153243922.pdf#page=108",
        "https://risos-apa-production-public.s3.amazonaws.com/DHS/REG_13521_20261021084330680.pdf#page=109",
    )
    defined_for = StateCode.RI

    def formula(spm_unit, period, parameters):
        # Per 218-RICR-20-00-2.15.5(B)(2): Dependent care expenses deducted
        # up to $200/month for children under age 2
        # up to $175/month for children age 2 and older or an incapacitated
        # adult living in the home and receiving cash assistance
        p = parameters(period).gov.states.ri.dhs.works.income.dependent_care
        person = spm_unit.members

        is_dependent = person("is_tax_unit_dependent", period)
        incapacitated_adult = person("is_adult", period.this_year) & person(
            "is_incapable_of_self_care", period.this_year
        )
        age = person("monthly_age", period)

        care_recipient = is_dependent | incapacitated_adult
        max_per_person = p.amount.calc(age)
        total_max_deduction = spm_unit.sum(max_per_person * care_recipient)

        childcare_expenses = spm_unit("childcare_expenses", period)
        adult_care_expenses = add(spm_unit, period, ["care_expenses"])

        return min_(childcare_expenses + adult_care_expenses, total_max_deduction)

    def formula_2025_02_16(spm_unit, period, parameters):
        p = parameters(period).gov.states.ri.dhs.works.income
        person = spm_unit.members
        year = period.this_year
        incapacitated_adult = person("is_adult", year) & person(
            "is_incapable_of_self_care", year
        )
        dependent_child = (
            person("is_tax_unit_dependent", year)
            & meets_dependent_child_age_test(
                person, period, p.dependent_child_age_limit
            )
            & ~incapacitated_adult
        )

        # Childcare expenses are a unit total, so sum the dependent children's caps.
        child_cap = p.dependent_care.amount.calc(person("monthly_age", period))
        childcare_cap = spm_unit.sum(where(dependent_child, child_cap, 0))
        childcare_deduction = min_(
            spm_unit("childcare_expenses", period), childcare_cap
        )

        adult_care = min_(
            person("care_expenses", period), p.dependent_care.adult_amount
        )
        adult_deduction = spm_unit.sum(where(incapacitated_adult, adult_care, 0))
        return childcare_deduction + adult_deduction
