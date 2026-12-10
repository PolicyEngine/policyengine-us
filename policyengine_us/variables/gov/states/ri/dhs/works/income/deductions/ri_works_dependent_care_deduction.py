from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ri.dhs.works.income._dependent_child import (
    age_in_month,
    is_dependent_child_in_case,
)


class ri_works_dependent_care_deduction(Variable):
    value_type = float
    entity = SPMUnit
    label = "Rhode Island Works dependent care deduction"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://risos-apa-production-public.s3.amazonaws.com/DHS/5362.pdf#page=7",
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

    def formula_2008_10_01(spm_unit, period, parameters):
        p = parameters(period).gov.states.ri.dhs.works.income
        person = spm_unit.members
        age = age_in_month(person, period)
        incapacitated_adult = (age >= p.dependent_child_age_limit.non_student) & person(
            "is_incapable_of_self_care", period.this_year
        )
        dependent_child = is_dependent_child_in_case(
            person, period, p.dependent_child_age_limit
        )
        child = dependent_child & ~incapacitated_adult
        excluded = (
            person("ri_works_is_excluded_from_assistance_unit", period)
            | person("receives_ssi", period)
            | (person("ssi", period) > 0)
            | (dependent_child & person("is_in_foster_care", period))
        )
        child_recipient = child & ~excluded
        adult_recipient = incapacitated_adult & ~excluded

        reported = person("ri_works_verified_dependent_care_expenses", period)
        has_reported_care = reported != -1
        paid_care = max_(reported, 0)
        child_cap = p.dependent_care.amount.calc(age)
        itemized_child_care = spm_unit.sum(
            where(child_recipient, min_(paid_care, child_cap), 0)
        )
        # Annual unit totals lack recipient allocations. Use them only when
        # there is no itemized childcare for the month.
        legacy_child_care = min_(
            max_(spm_unit("childcare_expenses", period), 0),
            spm_unit.sum(where(child_recipient, child_cap, 0)),
        )
        childcare = where(
            spm_unit.any(child & has_reported_care),
            itemized_child_care,
            legacy_child_care,
        )
        adult_care = where(
            has_reported_care, paid_care, max_(person("care_expenses", period), 0)
        )
        return childcare + spm_unit.sum(
            where(adult_recipient, min_(adult_care, p.dependent_care.adult_amount), 0)
        )
