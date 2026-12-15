from policyengine_us.model_api import *


class ri_taxable_earnings_for_state_unemployment_tax(Variable):
    value_type = float
    entity = Person
    label = "Rhode Island taxable earnings for state unemployment tax"
    documentation = (
        "Earnings subject to Rhode Island employer unemployment insurance. "
        "An employer-specific unemployment tax rate override at or above the "
        "year's highest experience rate selects the higher taxable wage base."
    )
    definition_period = YEAR
    unit = USD
    defined_for = StateCode.RI
    reference = (
        "https://webserver.rilegislature.gov/Statutes/TITLE28/28-43/28-43-7.htm",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.ri.tax.payroll.unemployment
        override = person("employer_state_unemployment_tax_rate_override", period)
        wage_base = p.taxable_wage_base + where(
            override >= p.highest_experience_rate,
            p.highest_experience_wage_base_increase,
            0,
        )
        return min_(person("irs_employment_income", period), wage_base)
