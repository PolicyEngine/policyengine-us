from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.az.hhs.tanf.eligibility.az_tanf_income_eligible import (
    annual_cents,
)
from policyengine_us.variables.household.demographic.age.age_in_month import (
    each_age_in_month,
)


class az_tanf_dependent_care_deduction(Variable):
    value_type = float
    entity = SPMUnit
    label = "Arizona TANF dependent care deduction"
    unit = USD
    definition_period = MONTH
    reference = "https://www.azleg.gov/ars/46/00292.htm"
    defined_for = StateCode.AZ

    # Keep fractional dollars until the final grant is floored.
    dtype = np.float64

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.az.hhs.tanf.income.deductions.care_expenses

        person = spm_unit.members
        # The yearly bill is spread over all months, so a month before birth,
        # entered as -1, keeps the limit for a child under two.
        age = max_(each_age_in_month(person, period), 0)

        # Per ARS 46-292, the disregard covers the actual amount billed for
        # the care of an adult or child dependent household member.
        # The limit follows the age entered for the month in monthly_age, or
        # the yearly age without one. One monthly_age amount for the whole year
        # puts a twelfth of it into every month.
        child_cents = annual_cents(spm_unit, "childcare_expenses", period.this_year)
        adult_cents = spm_unit.sum(
            annual_cents(person, "care_expenses", period.this_year)
        )
        expenses = (max_(child_cents, 0) + adult_cents) / (100 * MONTHS_IN_YEAR)

        # Calculate eligible deduction for dependents (based on age)
        is_dependent = person("is_tax_unit_dependent", period.this_year)
        dependent_amount = p.amounts.calc(age) * is_dependent

        # Total eligible deduction
        total_eligible = spm_unit.sum(dependent_amount)

        # Deduction is capped at actual care expenses
        return min_(expenses, total_eligible)
