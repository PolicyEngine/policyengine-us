from policyengine_us.model_api import *


class de_itemized_deductions_unit(Variable):
    value_type = float
    entity = TaxUnit
    label = "Delaware itemized deductions"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://revenuefiles.delaware.gov/2022/TY22_PIT-RSA_2022-02_PaperInteractive.pdf",  # § 1109
        "https://delcode.delaware.gov/title30/c011/sc02/index.html",
    )
    defined_for = StateCode.DE

    def formula(tax_unit, period, parameters):
        sources = parameters(
            period
        ).gov.states.de.tax.income.deductions.itemized.sources
        # add() returns None for an empty source list.
        deductions = add(tax_unit, period, sources) if len(sources) else 0
        # Under 30 Del. C. 1109(c), exclude income taxes after their share of the reduction.
        allowed_share = tax_unit(
            "itemized_taxable_income_deductions_allowed_share", period
        )
        return deductions * allowed_share
