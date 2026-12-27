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
        # C.G.S. 19a-754c(b)(1)(A)(iv) and (C)(v), 2023 revision: a silver plan.
        "https://www.cga.ct.gov/2023/pub/chap_368dd.htm#sec_19a-754c",
        # PDF pages 706-707
        "https://www.cga.ct.gov/2026/ACT/PA/PDF/2026PA-00068-R00SB-00001-PA.PDF#page=706",
        # Who gets Temporary Premium Assistance in 2026 and 2027.
        "https://help.accesshealthct.com/en_US/premium-assistance",
    )
    documentation = (
        "Covered Connecticut premium assistance for a tax unit that takes up "
        "Marketplace coverage in a silver plan, and zero otherwise. C.G.S. "
        "19a-754c(b)(1) covers people who are receiving coverage under a "
        "qualified health plan offered through the exchange at a silver level "
        "of coverage, so an eligible tax unit that does not enroll, or that "
        "chooses a bronze plan, gets nothing. Take-up is "
        "effective_takes_up_aca, as in assigned_aca_ptc. In 2026 and 2027 a "
        "bronze plan keeps the amount: Temporary Premium Assistance pays "
        "nearly the same to a household outside Covered Connecticut, but the "
        "model gives it only to households that aren't eligible for Covered "
        "Connecticut."
    )

    def formula(tax_unit, period, parameters):
        plan = tax_unit("selected_marketplace_plan_category", period)
        silver = plan == plan.possible_values.SILVER
        # In 2026 and 2027, Temporary Premium Assistance pays nearly the same to
        # a bronze plan's household, which the model leaves out of it.
        tpa = parameters(period).gov.states.ct.ahct.temporary_premium_assistance
        return (
            tax_unit("ct_covered_connecticut", period)
            * tax_unit("effective_takes_up_aca", period)
            * (silver | tpa.in_effect)
        )
