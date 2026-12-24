from policyengine_us.model_api import *


class assigned_ct_covered_connecticut(Variable):
    value_type = float
    entity = TaxUnit
    label = "Assigned Covered Connecticut Program premium assistance"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.CT
    reference = (
        "https://www.cga.ct.gov/current/pub/chap_368dd.htm#sec_19a-754c",
        # PDF pages 706-707
        "https://www.cga.ct.gov/2026/ACT/PA/PDF/2026PA-00068-R00SB-00001-PA.PDF#page=706",
    )
    documentation = (
        "Covered Connecticut premium assistance for a tax unit that takes up "
        "Marketplace coverage, and zero otherwise. C.G.S. 19a-754c(b)(1) "
        "covers people who are receiving coverage under a qualified health "
        "plan offered through the exchange, so an eligible tax unit that does "
        "not enroll gets nothing. Take-up is effective_takes_up_aca, as in "
        "assigned_aca_ptc. The rule that the plan be a silver plan is not "
        "modeled."
    )

    def formula(tax_unit, period, parameters):
        return tax_unit("ct_covered_connecticut", period) * tax_unit(
            "effective_takes_up_aca", period
        )
