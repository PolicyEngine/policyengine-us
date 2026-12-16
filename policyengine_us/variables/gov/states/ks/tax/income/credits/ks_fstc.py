from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ks.tax.income.credits.ks_non_refundable_credits import (
    applied_ks_credit,
)


class ks_fstc(Variable):
    value_type = float
    entity = TaxUnit
    label = "Kansas food sales tax credit"
    unit = USD
    definition_period = YEAR
    reference = (
        # K.S.A. 79-32,271(e): the credit applies "after all other credits" and
        # "shall not be refundable and may not be carried forward".
        "https://www.ksrevisor.gov/statutes/chapters/ch79/079_032_0271.html",
        "https://www.ksrevenue.gov/pdf/ip24.pdf#page=8",
    )
    defined_for = StateCode.KS

    def formula(tax_unit, period, parameters):
        return applied_ks_credit(tax_unit, period, parameters, "ks_fstc")
