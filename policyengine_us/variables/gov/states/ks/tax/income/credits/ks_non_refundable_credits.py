from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.tax.income.non_refundable_credit_cap import (
    applied_state_non_refundable_credit,
)


def ks_credit_order(period, parameters):
    """List Kansas's nonrefundable credits in the order Form K-40 subtracts them."""
    p = parameters(period).gov.states.ks.tax.income.credits
    return (
        p.nonrefundable_before_eitc
        + ["ks_nonrefundable_eitc"]
        + p.nonrefundable_after_eitc
    )


def applied_ks_credit(tax_unit, period, parameters, credit):
    """Return the part of a credit that reduces Kansas tax at its turn."""
    order = ks_credit_order(period, parameters)
    if credit not in order:
        return 0
    return applied_state_non_refundable_credit(
        tax_unit,
        period,
        order,
        "ks_income_tax_before_credits",
        credit,
        f"{credit}_potential",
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
