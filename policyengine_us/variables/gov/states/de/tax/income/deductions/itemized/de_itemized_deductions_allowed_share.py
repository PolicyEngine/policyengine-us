from policyengine_us.model_api import *


class de_itemized_deductions_allowed_share(Variable):
    value_type = float
    entity = TaxUnit
    label = "Share of Delaware itemized deductions allowed after section 68"
    unit = "/1"
    definition_period = YEAR
    defined_for = StateCode.DE
    reference = (
        # 30 Del. C. 1109(a), (c).
        "https://delcode.delaware.gov/title30/c011/sc02/index.html",
        "https://uscode.house.gov/us/usc/t26/s68/",
    )

    def formula(tax_unit, period, parameters):
        limitation = parameters(period).gov.irs.deductions.itemized.limitation
        share = "itemized_taxable_income_deductions_allowed_share"
        if not (limitation.applies and limitation.obbb.applies):
            return tax_unit(share, period)

        # Section 1109(a) gives federal non-itemizers what they could have
        # claimed if they itemized. That choice can change the QBI deduction.
        itemizing = get_itemization_branch(tax_unit, period, itemizes=True)
        return itemizing.calculate(share, period)
