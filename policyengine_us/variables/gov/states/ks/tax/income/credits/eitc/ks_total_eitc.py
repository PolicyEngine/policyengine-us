from policyengine_us.model_api import *


class ks_total_eitc(Variable):
    value_type = float
    entity = TaxUnit
    label = "Kansas total EITC amount (both nonrefundable and refundable)"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://www.ksrevenue.gov/pdf/ip21.pdf",
        "https://www.ksrevenue.gov/pdf/ip22.pdf",
        "https://www.ksrevenue.gov/pdf/ip25.pdf#page=8",
    )
    defined_for = StateCode.KS

    def formula(tax_unit, period, parameters):
        federal_eitc = tax_unit("eitc", period)
        p = parameters(period).gov.states.ks.tax.income.credits
        ssn_requirement_met = tax_unit("ks_eitc_ssn_requirement_met", period)
        return ssn_requirement_met * p.eitc_fraction * federal_eitc
