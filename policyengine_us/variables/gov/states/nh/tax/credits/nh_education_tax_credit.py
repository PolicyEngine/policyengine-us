from policyengine_us.model_api import *


class nh_education_tax_credit(Variable):
    value_type = float
    entity = TaxUnit
    label = "New Hampshire Education Tax Credit against modeled taxes"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://gc.nh.gov/rsa/html/V/77-G/77-G-3.htm",
        "https://gc.nh.gov/rsa/html/V/77-G/77-G-4.htm",
        "https://gc.nh.gov/legislation/2018/HB1686.html",
        "https://gc.nh.gov/rsa/html/V/77/77-mrg.htm",
    )
    defined_for = StateCode.NH

    def formula_2020(tax_unit, period, parameters):
        p = parameters(period).gov.states.nh.tax
        # We model only the interest and dividends tax, repealed in 2025.
        # Assume the taxpayer allocates the credit to that tax.
        if not p.income.in_effect:
            return 0
        donation = tax_unit(
            "nh_education_tax_credit_qualified_contributions", period
        )
        tax = tax_unit("nh_income_tax_before_credits", period)
        return min_(p.credits.education.rate.calc(donation), tax)
