from policyengine_us.model_api import *


class dc_tanf_gross_unearned_income(Variable):
    value_type = float
    entity = Person
    label = "DC Temporary Assistance for Needy Families (TANF) gross unearned income"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.DC

    reference = "https://code.dccouncil.gov/us/dc/council/code/sections/4-205.05#(4)"

    def formula(person, period, parameters):
        sources = parameters(period).gov.states.dc.dhs.tanf.income.sources.unearned
        total = add(person, period, sources)
        if "total_unemployment_compensation" not in sources:
            return total
        # A reported nonreceipt month overrides only the positive annual proxy.
        unemployment = person("total_unemployment_compensation", period)
        received = person("dc_power_receives_unemployment_compensation", period)
        return total - where(received, 0, max_(unemployment, 0))
