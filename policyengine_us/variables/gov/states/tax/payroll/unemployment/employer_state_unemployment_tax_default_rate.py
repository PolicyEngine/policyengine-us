from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.tax.payroll.unemployment._jurisdictions import (
    quarterly_state_unemployment_tax_rates,
    taxable_wage_weighted_unemployment_tax_rate,
)


class employer_state_unemployment_tax_default_rate(Variable):
    value_type = float
    entity = Person
    label = "Default employer state unemployment tax rate"
    documentation = (
        "Default employer-side state unemployment tax rate. Uses the state's "
        "new-employer rate or a statewide proxy for employer-specific schedules. "
        "When rates change within a year, it assumes that gross wages accrue "
        "evenly and weights each quarter's rate by the wages still taxable "
        "under the annual cap."
    )
    definition_period = YEAR
    unit = "/1"

    def formula(person, period, parameters):
        rates = quarterly_state_unemployment_tax_rates(person, period, parameters)
        if (rates == rates[0]).all():
            return rates[0]

        state = person.household("state_code_str", period)
        gross_wages = select(
            [state == "CA", (state == "MA") | (state == "NJ"), state == "RI"],
            [
                person("ca_payroll_tax_gross_wages", period),
                person("employment_income", period),
                person("irs_employment_income", period),
            ],
            default=person("payroll_tax_gross_wages", period),
        )
        taxable_wages = person("taxable_earnings_for_state_unemployment_tax", period)
        return taxable_wage_weighted_unemployment_tax_rate(
            rates, gross_wages, taxable_wages
        )
