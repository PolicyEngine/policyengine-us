from policyengine_us.model_api import *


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
        return wages * vt_child_care_covered_year_fraction(period)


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
        wages = person("employer_total_payroll_tax_gross_wages", period)
        return wages * vt_child_care_covered_year_fraction(period)
