from policyengine_us.model_api import *


class self_employment_tip_income(Variable):
    value_type = float
    entity = Person
    label = "Share of total tip income received in self-employment"
    documentation = (
        "Gross self-employment tips already included in tip_income. If only "
        "the total is supplied, assume the tips came from self-employment "
        "when the person has nonzero self-employment income and no wages. "
        "Supply the business portion when the person also earns wages or "
        "their tipped business breaks even."
    )
    unit = USD
    definition_period = YEAR
    reference = "https://www.irs.gov/pub/irs-pdf/f1040s1a.pdf#page=1"

    def formula(person, period, parameters):
        has_business_income = person("self_employment_income", period) != 0
        has_wages = person("employment_income", period) > 0
        return where(has_business_income & ~has_wages, person("tip_income", period), 0)
