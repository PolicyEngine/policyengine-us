from policyengine_us.model_api import *
from policyengine_us.variables.input.employer_payroll import payroll_value


def vt_child_care_covered_year_fraction(period):
    # Collection began July 1, 2024.
    return 1 / 2 if period.start.year == 2024 else 1


class vt_child_care_contribution_wages(Variable):
    value_type = float
    entity = Person
    label = "Vermont child care contribution wages"
    documentation = (
        "Wages subject to Vermont Child Care Contribution, following the "
        "income tax withholding wage base. For 2024, supply covered wages "
        "paid from July through December. The fallback assumes even pay "
        "throughout the year."
    )
    definition_period = YEAR
    unit = USD
    defined_for = StateCode.VT

    def formula(person, period, parameters):
        wages = person("irs_employment_income", period)
        estimate = max_(0, wages * vt_child_care_covered_year_fraction(period))
        return payroll_value(
            person, period, "vt_child_care_contribution_wages", estimate
        )


class employer_total_vt_child_care_contribution_wages(Variable):
    value_type = float
    entity = Person
    label = "Employer total Vermont child care contribution wages"
    documentation = (
        "Aggregate employer wages subject to Vermont Child Care Contribution "
        "for employer-only payroll tax calculations. Supply covered wages "
        "paid from July through December in 2024. The fallback assumes even "
        "pay throughout the year."
    )
    definition_period = YEAR
    unit = USD
    defined_for = StateCode.VT

    def formula(person, period, parameters):
        estimate = person("employer_vt_child_care_wage_estimate", period)
        return payroll_value(
            person, period, "employer_total_vt_child_care_contribution_wages", estimate
        )


class vt_child_care_covered_wages(Variable):
    value_type = float
    entity = Person
    label = "Vermont child care contribution covered wages"
    definition_period = YEAR
    unit = USD
    defined_for = StateCode.VT

    def formula(person, period, parameters):
        return max_(0, person("vt_child_care_contribution_wages", period))


class employer_vt_child_care_covered_wages(Variable):
    value_type = float
    entity = Person
    label = "Vermont child care contribution covered wages used for employer totals"
    definition_period = YEAR
    unit = USD
    defined_for = StateCode.VT

    def formula(person, period, parameters):
        return max_(
            0, person("employer_total_vt_child_care_contribution_wages", period)
        )


class employer_vt_child_care_wage_estimate(Variable):
    value_type = float
    entity = Person
    label = "Estimated Vermont Child Care Contribution wages for employer totals"
    definition_period = YEAR
    unit = USD
    defined_for = StateCode.VT

    def formula(person, period, parameters):
        wages = person("employer_total_payroll_tax_gross_wages", period)
        return wages * vt_child_care_covered_year_fraction(period)
