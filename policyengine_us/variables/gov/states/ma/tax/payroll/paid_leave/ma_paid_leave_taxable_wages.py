from policyengine_us.model_api import *
from policyengine_us.variables.input.employer_payroll import payroll_value


MONTHS_IN_QUARTER = 3


def ma_paid_leave_covered_year_fraction(period, parameters):
    quarters = period.get_subperiods(MONTH)[::MONTHS_IN_QUARTER]
    covered = 0
    for quarter in quarters:
        p = parameters(quarter).gov.states.ma.tax.payroll.paid_leave
        if p.family_rate > 0 or p.medical_rate > 0:
            covered += 1
    # A zero annual rate needs no adjustment to annual wages.
    return covered / len(quarters) if covered else 1


class ma_paid_leave_2019_q4_wages(Variable):
    value_type = float
    entity = Person
    label = "Massachusetts PFML wages paid in the fourth quarter of 2019"
    documentation = (
        "Covered gross wages paid October through December 2019, before "
        "the Social Security wage cap. If omitted, the contribution "
        "calculation estimates one quarter of annual wages."
    )
    definition_period = YEAR
    unit = USD
    defined_for = StateCode.MA
    end = "2019-12-31"
    reference = (
        "https://www.mass.gov/news/notice-to-massachusetts-employers-about-pfml-delay"
    )

    def formula_2019(person, period, parameters):
        wages = person("employment_income", period)
        estimate = wages * ma_paid_leave_covered_year_fraction(period, parameters)
        return payroll_value(person, period, "ma_paid_leave_2019_q4_wages", estimate)


class ma_paid_leave_taxable_wages(Variable):
    value_type = float
    entity = Person
    label = "Massachusetts PFML taxable wages"
    documentation = (
        "Wages subject to Massachusetts PFML contributions, including federal "
        "pre-tax payroll deductions and capped at the Social Security "
        "contribution and benefit base."
    )
    definition_period = YEAR
    unit = USD
    defined_for = StateCode.MA

    def formula(person, period, parameters):
        wages = person("employment_income", period)
        fraction = ma_paid_leave_covered_year_fraction(period, parameters)
        if fraction < 1:
            wages = payroll_value(
                person, period, "ma_paid_leave_2019_q4_wages", wages * fraction
            )
        return min_(
            max_(0, wages), parameters(period).gov.irs.payroll.social_security.cap
        )


class employer_total_ma_paid_leave_taxable_wages(Variable):
    value_type = float
    entity = Person
    label = "Employer total Massachusetts PFML taxable wages"
    documentation = (
        "Aggregate employer wages subject to Massachusetts PFML contributions "
        "for employer-only payroll tax calculations. Supply wages paid during "
        "the covered quarter in 2019, after applying the annual cap to "
        "each worker's covered wages."
    )
    definition_period = YEAR
    unit = USD
    defined_for = StateCode.MA

    def formula(person, period, parameters):
        estimate = person("employer_ma_paid_leave_wage_estimate", period)
        return payroll_value(
            person, period, "employer_total_ma_paid_leave_taxable_wages", estimate
        )


class employer_ma_paid_leave_covered_wages(Variable):
    value_type = float
    entity = Person
    label = "Massachusetts PFML covered wages used for employer totals"
    documentation = (
        "Uses reported covered wages when available. In 2019, estimates "
        "covered wages from one quarter of gross annual payroll, limited by "
        "annual taxable Social Security payroll when available. If the only "
        "reported payroll is already capped, uses one quarter of that total. "
        "Supply covered wages for an exact total with individual wage caps."
    )
    definition_period = YEAR
    unit = USD
    defined_for = StateCode.MA

    def formula(person, period, parameters):
        return max_(0, person("employer_total_ma_paid_leave_taxable_wages", period))


class employer_ma_paid_leave_wage_estimate(Variable):
    value_type = float
    entity = Person
    label = "Estimated Massachusetts PFML covered wages for employer totals"
    definition_period = YEAR
    unit = USD
    defined_for = StateCode.MA

    def formula(person, period, parameters):
        ss_wages = max_(
            0, person("employer_total_taxable_earnings_for_social_security", period)
        )
        estimate = ss_wages
        fraction = ma_paid_leave_covered_year_fraction(period, parameters)
        if fraction < 1:
            cap = parameters(period).gov.irs.payroll.social_security.cap
            gross_wages = person("employer_total_payroll_tax_gross_wages", period)
            gross_wages = where(gross_wages > 0, gross_wages, ss_wages)
            headcount = person("employer_headcount", period)
            limit = where(ss_wages > 0, ss_wages, headcount * cap)
            estimate = min_(fraction * gross_wages, limit)
        return estimate
