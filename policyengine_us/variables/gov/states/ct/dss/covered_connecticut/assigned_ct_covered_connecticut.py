from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ct.dss.covered_connecticut.ct_covered_connecticut import (
    federal_credit_abolished,
)
from policyengine_us.variables.gov.states.de.dss.poc.de_poc_countable_income import (
    reported,
)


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
        "C.G.S. 19a-754c(b)(1) requires enrollment in a silver Marketplace "
        "plan. Take-up is effective_takes_up_aca, as in assigned_aca_ptc. "
        "Entering false for enrolls_in_aca_marketplace also stops the payment. "
        "In 2026 and 2027 the model still pays for a bronze plan unless "
        "the federal credit is abolished. "
        "This is a known model limitation. The statute has no bronze exception. "
        "Temporary Premium Assistance would pay nearly as much, but the model "
        "excludes tax units eligible for Covered Connecticut from that aid."
    )

    def formula(tax_unit, period, parameters):
        plan = tax_unit("selected_marketplace_plan_category", period)
        silver = plan == plan.possible_values.SILVER
        bronze = plan == plan.possible_values.BRONZE
        # Known model limitation in 2026 and 2027. The bronze payment stays
        # because the model blocks similar Temporary Premium Assistance.
        # The statute still requires silver coverage.
        tpa = parameters(period).gov.states.ct.ahct.temporary_premium_assistance
        allow_bronze = tpa.in_effect and not federal_credit_abolished(
            parameters, period
        )
        # Calculated enrollment reads this payment, so read only an entry.
        enrolled = True
        entered = reported(tax_unit, "enrolls_in_aca_marketplace", period)
        if entered.any():
            enrolled = ~entered | tax_unit("enrolls_in_aca_marketplace", period)
        return (
            tax_unit("ct_covered_connecticut", period)
            * tax_unit("effective_takes_up_aca", period)
            * (silver | (bronze & allow_bronze))
            * enrolled
        )
