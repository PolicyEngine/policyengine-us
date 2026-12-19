from policyengine_us.model_api import *


class aca_ptc_below_fpl_exception(Variable):
    value_type = bool
    entity = TaxUnit
    label = "ACA PTC below-FPL exception"
    documentation = (
        "Whether a tax unit with household income below 100% of the poverty line "
        "is treated as an applicable taxpayer, under either the lawfully present "
        "immigrant rule (26 CFR 1.36B-2(b)(5)) or the advance credit payment rule "
        "(26 CFR 1.36B-2(b)(6))."
    )
    definition_period = YEAR
    reference = (
        "https://www.ecfr.gov/current/title-26/section-1.36B-2#p-1.36B-2(b)(5)",
        "https://www.ecfr.gov/current/title-26/section-1.36B-2#p-1.36B-2(b)(6)",
    )

    def formula(tax_unit, period, parameters):
        immigration_exception = tax_unit(
            "aca_ptc_below_fpl_immigration_exception", period
        )
        advance_payment_exception = tax_unit(
            "aca_ptc_below_fpl_advance_payment_exception", period
        )
        return immigration_exception | advance_payment_exception
