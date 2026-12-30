from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.tanf.cash.income._farm_and_partnership_profit import (
    farm_and_partnership_profit,
)


class ca_tanf_farm_and_partnership_profit(Variable):
    value_type = float
    entity = Person
    label = "California CalWORKs profit from farming and from working in a partnership"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.CA
    reference = (
        "https://www.cdss.ca.gov/ord/entres/getinfo/pdf/10EAS.pdf#page=10",
        "https://www.cdss.ca.gov/ord/entres/getinfo/pdf/10EAS.pdf#page=38",
    )

    def formula(person, period, parameters):
        # MPP 44-113.212: a loss counts as zero.
        return farm_and_partnership_profit(person, period)
