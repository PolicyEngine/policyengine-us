from policyengine_us.model_api import *


def ma_paid_leave_covered_year_fraction(period):
    # Contributions began in the fourth quarter of 2019.
    return 1 / 4 if period.start.year == 2019 else 1


class ma_paid_leave_2019_q4_wages(Variable):
    value_type = float
    entity = Person
    label = "Massachusetts PFML wages paid in the fourth quarter of 2019"
    documentation = (
        "Covered gross wages paid October through December 2019, before "
        "the Social Security wage cap. Defaults to one quarter of annual wages."
    )
    definition_period = YEAR
    unit = USD
    defined_for = StateCode.MA
    end = "2019-12-31"
    reference = (
        "https://www.mass.gov/news/notice-to-massachusetts-employers-about-pfml-delay"
    )

    def formula_2019(person, period, parameters):
        return person(
            "employment_income", period
        ) * ma_paid_leave_covered_year_fraction(period)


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
        wages = where(
            ma_paid_leave_covered_year_fraction(period) < 1,
            person("ma_paid_leave_2019_q4_wages", period),
            person("employment_income", period),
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
        "the covered quarter in 2019, after each worker's cap. The fallback "
        "uses one quarter of the annual aggregate Social Security taxable "
        "earnings in 2019."
    )
    definition_period = YEAR
    unit = USD
    defined_for = StateCode.MA

    def formula(person, period, parameters):
        wages = person("employer_total_taxable_earnings_for_social_security", period)
        return wages * ma_paid_leave_covered_year_fraction(period)
