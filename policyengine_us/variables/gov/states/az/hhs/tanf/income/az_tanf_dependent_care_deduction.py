from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.az.hhs.tanf.eligibility.az_tanf_income_eligible import (
    annual_cents,
)
from policyengine_us.variables.gov.states.vt.dcf.ccfap.vt_ccfap_child_bill import (
    itemizes_childcare_charges,
)
from policyengine_us.variables.household.demographic.age.age_in_month import (
    each_age_in_month,
)

# A.R.S. § 46-292(P)(1) was in force on December 30, 2026, but the page
# gives no start date for this sentence. Keep pooling before January 2026.
FIRST_MONTH_BY_PERSON = (2026, 1)


def care_deduction_by_person(spm_unit, year, limit, child_cents, pooled_result):
    """Cap each dependent's monthly care costs at their own limit."""
    person = spm_unit.members
    monthly = 100 * MONTHS_IN_YEAR
    adult = max_(annual_cents(person, "care_expenses", year), 0) / monthly
    charge = max_(annual_cents(person, "pre_subsidy_childcare_expenses", year), 0)
    # A bill on a nondependent leaves the recipient unknown.
    unknown = spm_unit.any((limit == 0) & ((adult > 0) | (charge > 0)))

    # Both kinds of care for one person share a single limit.
    own_care = min_(adult, limit)
    room = limit - own_care
    bill = max_(child_cents, 0) / monthly
    charges = spm_unit.sum(charge)
    share = np.divide(bill, charges, out=np.zeros_like(bill), where=charges > 0)
    by_child = spm_unit.sum(min_(charge * spm_unit.project(share), room))
    pooled = min_(bill, spm_unit.sum(room))
    itemized = itemizes_childcare_charges(spm_unit, year)
    result = spm_unit.sum(own_care) + where(itemized, by_child, pooled)
    return where(unknown, pooled_result, result)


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

        # Preserve the comparison of sums for earlier months and bills
        # reported on a nondependent.
        total_eligible = spm_unit.sum(dependent_amount)
        pooled_result = min_(expenses, total_eligible)
        if (period.start.year, period.start.month) < FIRST_MONTH_BY_PERSON:
            return pooled_result
        return care_deduction_by_person(
            spm_unit, period.this_year, dependent_amount, child_cents, pooled_result
        )
