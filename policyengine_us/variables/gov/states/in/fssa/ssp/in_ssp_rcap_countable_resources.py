from policyengine_us.model_api import *


class in_ssp_rcap_countable_resources(Variable):
    value_type = float
    entity = Person
    label = "Indiana RCAP individual countable resources at the start of the month"
    definition_period = MONTH
    defined_for = StateCode.IN
    reference = "https://www.in.gov/fssa/ompp/files/Medicaid_PM_2600.pdf#page=55"
    unit = USD
    documentation = "Supply individual opening resources before adding a co-resident spouse. Otherwise use annual liquid assets and nonexempt second-home equity."

    def formula(person, period, parameters):
        year = period.this_year
        liquid = person("ssi_countable_resources", year).astype(float)
        value = max_(person("second_residence_value", year).astype(float), 0)
        # Allocate the tax unit's secured debt in proportion to ownership.
        total = person.tax_unit.sum(value)
        debt = person.tax_unit("second_home_mortgage_balance", year) + person.tax_unit(
            "second_home_non_acquisition_debt", year
        )
        equity = value * max_(1 - max_(debt, 0) / where(total > 0, total, 1), 0)
        exempt = person("in_ssp_rcap_second_home_exempt", period)
        return liquid + where(exempt, 0, equity)
