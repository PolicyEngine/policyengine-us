from policyengine_us.model_api import *
from policyengine_us.variables.gov.irs.income.taxable_income.deductions.itemizing.itemized_taxable_income_deductions import (
    calculate_itemized_deduction_before_rounding,
)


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

    def __init__(self, baseline_variable=None):
        super().__init__(baseline_variable)
        # States multiply this fraction by their own deduction bases.
        # Rounding it to float32 first can change the final dollar amount.
        self.dtype = np.float64

    def formula(tax_unit, period, parameters):
        if not parameters(period).gov.irs.deductions.itemized.limitation.obbb.applies:
            return 1

        total = tax_unit("total_itemized_taxable_income_deductions", period)
        reduction = calculate_itemized_deduction_before_rounding(
            tax_unit, period, parameters, "itemized_taxable_income_deductions_reduction"
        )
        fraction = np.zeros_like(total, dtype=np.float64)
        np.divide(reduction, total, out=fraction, where=total > 0, dtype=np.float64)
        return 1 - fraction
