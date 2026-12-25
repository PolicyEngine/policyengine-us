from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ks.tax.income.credits.ks_non_refundable_credits import (
    ks_credit_order,
)
from policyengine_us.variables.gov.states.tax.income.non_refundable_credit_cap import (
    applied_state_non_refundable_credit,
)


class ks_cdcc(Variable):
    value_type = float
    entity = TaxUnit
    label = "Kansas child and dependent care expenses credit"
    unit = USD
    definition_period = YEAR
    reference = (
        # K.S.A. 79-32,111c(b): the credit "shall not exceed the amount of the
        # tax imposed by K.S.A. 79-32,110".
        "https://www.ksrevisor.gov/statutes/chapters/ch79/079_032_0111c.html",
        "https://www.ksrevenue.gov/pdf/ip25.pdf#page=8",
    )
    defined_for = StateCode.KS

    def formula(tax_unit, period, parameters):
        order = ks_credit_order(period, parameters)
        if "ks_cdcc" not in order:
            return 0
        return applied_state_non_refundable_credit(
            tax_unit,
            period,
            order,
            "ks_income_tax_before_credits",
            "ks_cdcc",
            "ks_cdcc_potential",
        )
