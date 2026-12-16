from policyengine_us.model_api import *


def ks_credit_order(period, parameters):
    """List Kansas's nonrefundable credits in the order Form K-40 subtracts them."""
    p = parameters(period).gov.states.ks.tax.income.credits
    return (
        p.nonrefundable_before_eitc
        + ["ks_nonrefundable_eitc"]
        + p.nonrefundable_after_eitc
    )


class ks_non_refundable_credits(Variable):
    value_type = float
    entity = TaxUnit
    label = "Kansas nonrefundable income tax credits"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://www.ksrevenue.gov/pdf/ip21.pdf",
        "https://www.ksrevenue.gov/pdf/ip22.pdf",
    )
    defined_for = StateCode.KS

    def formula(tax_unit, period, parameters):
        return add(tax_unit, period, ks_credit_order(period, parameters))
