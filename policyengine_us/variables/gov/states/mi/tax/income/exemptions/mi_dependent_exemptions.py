from policyengine_us.model_api import *


class mi_dependent_exemptions(Variable):
    value_type = float
    entity = TaxUnit
    label = "Michigan dependent exemptions"
    defined_for = StateCode.MI
    unit = USD
    definition_period = YEAR
    documentation = (
        "Calculate the personal exemption amount for dependents the tax unit can claim."
    )
    reference = (
        "https://www.legislature.mi.gov/Laws/MCL?objectName=mcl-206-30",
        "https://www.legislature.mi.gov/Publications/TaxpayerGuide.pdf",
        "https://www.michigan.gov/taxes/-/media/Project/Websites/taxes/Forms/IIT/TY2025/MI-1040-Book.pdf#page=10",
        "https://www.irs.gov/pub/irs-prior/p501--2025.pdf#page=11",
    )

    def formula(tax_unit, period, parameters):
        p = parameters(period).gov.states.mi.tax.income.exemptions
        filers = add(tax_unit, period, ["is_tax_unit_head_or_spouse"])
        dependent_taxpayer = tax_unit(
            "head_or_spouse_is_dependent_elsewhere_without_filing_exception", period
        )
        own_dependents = max_(tax_unit("tax_unit_size", period) - filers, 0)
        return where(dependent_taxpayer, 0, own_dependents) * p.personal
