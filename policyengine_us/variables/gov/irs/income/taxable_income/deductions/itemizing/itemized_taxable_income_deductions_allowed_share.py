from policyengine_us.model_api import *


class itemized_taxable_income_deductions_allowed_share(Variable):
    value_type = float
    entity = TaxUnit
    label = "Share of itemized deductions allowed after the section 68 reduction"
    unit = "/1"
    definition_period = YEAR
    reference = (
        # P.L. 119-21, sec. 70111, PDF pages 94-95.
        "https://www.govinfo.gov/content/pkg/PLAW-119publ21/pdf/PLAW-119publ21.pdf#page=94",
    )

    def formula(tax_unit, period, parameters):
        if not parameters(period).gov.irs.deductions.itemized.limitation.obbb.applies:
            return 1

        total = tax_unit("total_itemized_taxable_income_deductions", period)
        reduction = tax_unit("itemized_taxable_income_deductions_reduction", period)
        allowed_share = np.ones_like(total)
        mask = total > 0
        allowed_share[mask] = 1 - reduction[mask] / total[mask]
        return allowed_share
