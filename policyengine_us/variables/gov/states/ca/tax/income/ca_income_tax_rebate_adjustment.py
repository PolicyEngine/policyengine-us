from policyengine_us.model_api import *


class ca_income_tax_rebate_adjustment(Variable):
    value_type = float
    entity = TaxUnit
    label = "CA income tax rebate adjustment"
    documentation = (
        "Rebates included in this year's CA refundable-credit total. "
        "Only registered rebates in the dated credit list are restored; "
        "ordinary credits and other credit calculations remain unchanged."
    )
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.CA

    def formula(tax_unit, period, parameters):
        credits = parameters(period).gov.states.ca.tax.income.credits.refundable
        rebates = ["ca_middle_class_tax_refund"]
        included = [rebate for rebate in rebates if rebate in credits]
        return add(tax_unit, period, included) if included else 0
