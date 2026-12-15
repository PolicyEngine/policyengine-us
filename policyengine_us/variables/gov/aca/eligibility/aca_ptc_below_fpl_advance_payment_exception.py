from policyengine_us.model_api import *


class aca_ptc_below_fpl_advance_payment_exception(Variable):
    value_type = bool
    entity = TaxUnit
    label = "ACA PTC below-FPL advance payment exception"
    documentation = (
        "Whether a tax unit with household income below 100% of the poverty line "
        "is treated as an applicable taxpayer because advance premium tax credit "
        "payments were made on an Exchange estimate of 100% to 400% of the poverty "
        "line (26 CFR 1.36B-2(b)(6)). Advance payments for anyone's coverage in "
        "the tax unit meet the rule. Enrollment and the other applicable-taxpayer "
        "conditions are checked where this exception is read."
    )
    definition_period = YEAR
    reference = "https://www.ecfr.gov/current/title-26/section-1.36B-2#p-1.36B-2(b)(6)"

    def formula(tax_unit, period, parameters):
        # (b)(6)(i)(A) and (C): the taxpayer or a family member enrolls, and
        # advance credit payments are paid for one or more months.
        advance_paid = tax_unit.any(
            tax_unit.members("aca_advance_ptc_paid_on_eligible_estimate", period)
        )
        below_fpl = tax_unit("aca_magi_fraction", period) < 1
        return advance_paid & below_fpl
