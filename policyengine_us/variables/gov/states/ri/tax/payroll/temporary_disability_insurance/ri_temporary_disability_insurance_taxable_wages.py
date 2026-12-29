from policyengine_us.model_api import *


class ri_temporary_disability_insurance_excluded(Variable):
    value_type = bool
    entity = Person
    label = "Employment excluded from Rhode Island temporary disability insurance"
    documentation = (
        "The person's employment is outside Rhode Island TDI coverage, "
        "for example because their town does not participate."
    )
    definition_period = YEAR
    default_value = False
    defined_for = StateCode.RI
    reference = "https://webserver.rilegislature.gov/Statutes/TITLE28/28-39/28-39-3.htm"


class ri_temporary_disability_insurance_taxable_wages(Variable):
    value_type = float
    entity = Person
    label = "Rhode Island temporary disability insurance taxable wages"
    documentation = (
        "Wages subject to Rhode Island temporary disability insurance "
        "contributions, following the income tax wage base."
    )
    definition_period = YEAR
    unit = USD
    defined_for = StateCode.RI

    def formula(person, period, parameters):
        p = parameters(period).gov.states.ri.tax.payroll.temporary_disability_insurance
        excluded = person("ri_temporary_disability_insurance_excluded", period)
        wages = min_(person("irs_employment_income", period), p.taxable_wage_base)
        return where(excluded, 0, wages)
