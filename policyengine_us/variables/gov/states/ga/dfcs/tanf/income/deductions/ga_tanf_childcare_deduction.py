from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ga.dfcs.tanf.income._rounding import (
    truncate_monthly_amount,
)


class ga_tanf_childcare_deduction(Variable):
    value_type = float
    entity = SPMUnit
    label = "Georgia TANF childcare deduction"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://pamms.dhs.ga.gov/dfcs/tanf/1615/",
        "https://pamms.dhs.ga.gov/dfcs/tanf/1605/",
        "https://pamms.dhs.ga.gov/dfcs/tanf/1610/",
    )
    defined_for = StateCode.GA

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.ga.dfcs.tanf.income.deductions
        person = spm_unit.members
        dependent = person("is_tax_unit_dependent", period)
        # PAMMS 1615 also covers "the care of an incapacitated individual
        # in the home" at the $175 tier for individuals age two or above.
        incapacitated_adult = person("is_adult", period.this_year) & person(
            "is_incapable_of_self_care", period.this_year
        )
        age = person("age_in_month", period)
        # PAMMS 1615 lowers the limit the month after the second birthday.
        # A change in yearly age alone does not establish a January birthday.
        previous = period.offset(-1)
        reported = person("medicaid_ltss_monthly_age_explicit_marker", previous)
        limit_age = where(reported, person("age_in_month", previous), age)
        childcare_expenses = truncate_monthly_amount(
            spm_unit("childcare_expenses", period)
        )
        # PAMMS 1615: "$200 monthly for each child under the age of two"
        # and "$175 monthly for each individual age two or above"
        # PAMMS 1605: Childcare is an earned income deduction applied
        # in order after work expense
        # The family reports one child care bill, but each incapacitated
        # adult has a separate bill and cannot share a limit (PAMMS 1615).
        child_limit = spm_unit.sum(
            p.childcare.calc(limit_age) * (dependent & ~incapacitated_adult)
        )
        adult_expenses = truncate_monthly_amount(person("care_expenses", period))
        adult_deduction = spm_unit.sum(
            min_(adult_expenses, p.childcare.calc(age)) * incapacitated_adult
        )
        return min_(childcare_expenses, child_limit) + adult_deduction
