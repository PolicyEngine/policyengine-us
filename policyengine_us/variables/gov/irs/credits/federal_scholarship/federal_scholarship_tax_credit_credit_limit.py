from policyengine_us.model_api import *


class federal_scholarship_tax_credit_credit_limit(Variable):
    value_type = float
    entity = TaxUnit
    label = "Federal Scholarship Tax Credit tax-liability limit"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://uscode.house.gov/us/usc/t26/s25F/",
        "https://uscode.house.gov/us/usc/t26/s26/",
        "https://uscode.house.gov/us/usc/t26/s24/",
    )

    def formula_2027_01_01(tax_unit, period, parameters):
        p = parameters(period).gov.irs.credits.federal_scholarship
        preceding_credits = (
            add(tax_unit, period, p.preceding_credits) if p.preceding_credits else 0
        )
        liability = tax_unit("income_tax_before_credits", period)
        preceding_ctc = tax_unit("ctc_reserved_for_scholarship_credit", period)
        return max_(liability - preceding_credits - preceding_ctc, 0)
