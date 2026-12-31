from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.hi.tax.payroll.temporary_disability_insurance.hi_temporary_disability_insurance_qualified import (
    has_input,
    previous_year_covered_employment,
)


class hi_temporary_disability_insurance_taxable_wages(Variable):
    value_type = float
    entity = Person
    label = "Hawaii temporary disability insurance taxable wages"
    documentation = (
        "Wages subject to the Hawaii temporary disability insurance employee "
        "contribution. HRS 392-43(b)(2) caps wages week by week, so the annual "
        "cap multiplies the maximum weekly wage base by weeks worked, or by 52 "
        "when weeks worked went unreported. An even weekly wage reaches the "
        "largest amount the weekly cap allows, so this amount is an upper limit "
        "for a worker with one employer who passes the annual qualification "
        "test. With weeks entered for this year and uncovered prior "
        "employment, only payrolls after both minimums have been reached "
        "count, at even weekly pay after exclusions. Pay that rises during "
        "such a year can owe more."
    )
    definition_period = YEAR
    unit = USD
    defined_for = StateCode.HI
    reference = (
        "https://data.capitol.hawaii.gov/hrscurrent/Vol07_Ch0346-0398/HRS0392/HRS_0392-0043.htm",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.hi.tax.payroll.temporary_disability_insurance
        wages = person("hi_temporary_disability_insurance_wages", period)
        weeks = person("weeks_worked", period)
        counted_weeks = where(weeks > 0, min_(weeks, WEEKS_IN_YEAR), WEEKS_IN_YEAR)
        capped_wages = min_(wages, p.maximum_weekly_wage_base * counted_weeks)
        prior_covered = previous_year_covered_employment(person, period.last_year)
        q = p.qualification
        # The payroll reaching either minimum cannot itself be charged.
        # Use total cents to avoid rounding a fractional weekly wage.
        cents = round_(wages.astype(float) * 100)
        weeks_for_pay = np.ceil(
            q.minimum_wages * 100 * counted_weeks.astype(float) / max_(cents, 1)
        )
        waiting_weeks = max_(q.minimum_weeks, weeks_for_pay)
        remaining = max_(counted_weeks - waiting_weeks, 0)
        weekly = min_(wages / counted_weeks, p.maximum_weekly_wage_base)
        # Without an entry for this year, Core carries an earlier year's weeks.
        weeks_entered = has_input(person.simulation, "weeks_worked", period)
        counts_all = prior_covered | (weeks == 0) | (not weeks_entered)
        capped_wages = where(counts_all, capped_wages, weekly * remaining)
        qualified = person("hi_temporary_disability_insurance_qualified", period)
        return where(qualified, capped_wages, 0)
