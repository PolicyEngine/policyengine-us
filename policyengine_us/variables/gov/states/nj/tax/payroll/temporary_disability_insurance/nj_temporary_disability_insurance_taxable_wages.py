from policyengine_us.model_api import *


class nj_public_employment_excluded_from_temporary_disability_insurance(Variable):
    value_type = bool
    entity = Person
    label = "New Jersey public employment excluded from temporary disability insurance"
    documentation = (
        "All of this worker's wages are from public employment outside New "
        "Jersey temporary disability insurance. Family leave coverage continues."
    )
    definition_period = YEAR
    default_value = False
    defined_for = StateCode.NJ
    reference = (
        "https://www.nj.gov/labor/myleavebenefits/employer/index.shtml",
        "https://www.nj.gov/labor/myunemployment/assets/pdfs/UI_statute.pdf#page=60",
    )


class nj_temporary_disability_insurance_taxable_wages(Variable):
    value_type = float
    entity = Person
    label = "New Jersey temporary disability insurance taxable wages"
    documentation = (
        "Wages subject to New Jersey temporary disability insurance "
        "contributions, including federal pre-tax payroll deductions."
    )
    definition_period = YEAR
    unit = USD
    defined_for = StateCode.NJ

    def formula(person, period, parameters):
        p = parameters(period).gov.states.nj.tax.payroll.temporary_disability_insurance
        excluded = person(
            "nj_public_employment_excluded_from_temporary_disability_insurance", period
        )
        wages = max_(0, person("employment_income", period))
        return where(excluded, 0, min_(wages, p.taxable_wage_base))
