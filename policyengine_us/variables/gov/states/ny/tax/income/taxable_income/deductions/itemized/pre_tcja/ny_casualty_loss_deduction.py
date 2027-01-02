from policyengine_us.model_api import *


class ny_casualty_loss_deduction(Variable):
    value_type = float
    entity = TaxUnit
    label = "NY casualty loss deduction"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://www.nysenate.gov/legislation/laws/TAX/615",
        "https://www.tax.ny.gov/pit/file/itemized-deductions.htm",
        "https://www.tax.ny.gov/pdf/2025/inc/it196i_2025.pdf#page=4",
    )
    defined_for = StateCode.NY
    documentation = """
    NY Tax Law § 615 requires itemized deductions to be computed using
    pre-TCJA federal rules. Unlike federal rules post-2017, NY still
    allows casualty and theft loss deductions not limited to federally
    declared disasters. Each casualty is reduced by $100, and the 10% AGI
    floor still applies.
    """

    def formula(tax_unit, period, parameters):
        # NY uses pre-TCJA rules: casualty losses are still deductible
        # (not limited to federally declared disasters like federal post-2017)
        # A dependent's loss belongs on the dependent's own return.
        loss = tax_unit_non_dep_add(tax_unit, period, ["casualty_loss"])
        p = parameters(period).gov.irs.deductions.itemized.casualty
        # IT-196 worksheet line 11: $100 per casualty. The model has one loss
        # amount per person, so it takes the $100 off once per return.
        reduced_loss = max_(loss - p.per_casualty_reduction, 0)
        # IT-196 line 17: 10% of recomputed federal AGI (IT-201 line 19a).
        positive_agi = max_(0, tax_unit("ny_recomputed_federal_agi", period))
        # Apply the 10% AGI floor (pre-TCJA rule)
        return max_(reduced_loss - positive_agi * p.floor, 0)
