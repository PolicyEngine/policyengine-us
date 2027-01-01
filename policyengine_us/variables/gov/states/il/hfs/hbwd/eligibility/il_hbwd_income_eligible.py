from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.tax_unit_fpg import fpg
from policyengine_us.variables.gov.states.il.hfs.hbwd.income.il_hbwd_countable_income import (
    dependent_child,
)
from policyengine_us.variables.gov.states.il.hfs._yearly_countable_income import (
    HBWD_TABLE_START,
    MONTH_TO_YEAR_CENTS,
    hbwd_input_cents,
    yearly_countable_income,
)


class il_hbwd_income_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Illinois Health Benefits for Workers with Disabilities income eligible"
    definition_period = MONTH
    reference = (
        "https://www.law.cornell.edu/regulations/illinois/Ill-Admin-Code-tit-89-SS-120.510",
        "https://hfs.illinois.gov/medicalprograms/hbwd/eligibility.html",
    )
    defined_for = StateCode.IL

    def formula(person, period, parameters):
        p = parameters(period).gov.states.il.hfs.hbwd.eligibility
        earned, other = yearly_countable_income(
            person,
            period,
            parameters,
            senior=False,
            hbwd_eligibility=period.start >= HBWD_TABLE_START,
        )
        unit = person.spm_unit.reference_entity
        child = dependent_child(person, period)
        income = unit.sum(where(child, 0, earned) + other)
        # A young applicant still counts their own wages under 120.510(f)(1).
        own = where(child, earned, 0)
        name = "il_hbwd_countable_income"
        income = hbwd_input_cents(
            unit, name, period, unit.project(income) + own, project=True
        )
        guideline = person.spm_unit("spm_unit_fpg", period.this_year).astype(float)
        limit = guideline * p.income.limit
        if period.start < HBWD_TABLE_START:
            return income <= limit * 100
        # Section 120.510(f) lists no parental income for a child applicant.
        # An entered family budget therefore applies only to the adult test.
        if child.any():
            year = period.this_year
            group = person.household("state_group_str", year)
            income = where(child, earned + other, income)
            limit = where(
                child, fpg(1, group, year, parameters) * p.income.limit, limit
            )
        # PM 06-24-06 and WAG 15-04-03 examples 1-4 drop cents from each
        # monthly source and expense. An entered budget is one amount.
        # Compare whole dollars to the full 350% limit.
        return np.floor(income / MONTH_TO_YEAR_CENTS) <= limit / 12
