from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.nj.tax.payroll.temporary_disability_insurance.nj_temporary_disability_insurance_taxable_wages import (
    covered_disability_wages,
)


class nj_employer_temporary_disability_insurance_contribution(Variable):
    value_type = float
    entity = Person
    label = "New Jersey employer temporary disability insurance contribution"
    documentation = (
        "Employer contribution to the New Jersey State disability benefits fund "
        "at the new-employer rate, on wages up to the unemployment insurance "
        "taxable wage base. Public wages outside coverage are excluded before "
        "applying that limit. Employers with an approved private disability plan "
        "do not pay it; the model assumes coverage under the State plan."
    )
    definition_period = YEAR
    unit = USD
    defined_for = StateCode.NJ
    reference = (
        "https://www.nj.gov/labor/ea/employer-services/rate-info/",
        "https://www.nj.gov/labor/myunemployment/assets/pdfs/UI_statute.pdf#page=65",
    )

    def formula(person, period, parameters):
        rate = person(
            "nj_employer_temporary_disability_insurance_contribution_rate", period
        )
        ui_wages = person("nj_taxable_earnings_for_state_unemployment_tax", period)
        return rate * covered_disability_wages(person, period, ui_wages)
