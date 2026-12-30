from policyengine_us.model_api import *
from policyengine_us.variables.gov.irs.income.taxable_income.deductions.itemizing.itemized_taxable_income_deductions import (
    itemized_amounts,
)


def section_68_allowed_share(total, reduction):
    fraction = np.zeros_like(total, dtype=np.float64)
    np.divide(reduction, total, out=fraction, where=total > 0, dtype=np.float64)
    return max_(0, 1 - fraction)


class itemized_taxable_income_deductions_allowed_share(Variable):
    value_type = float
    dtype = np.float64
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

        total, reduction = itemized_amounts(tax_unit, period, parameters)
        return section_68_allowed_share(total, reduction)
