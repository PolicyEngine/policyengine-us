from policyengine_us.model_api import *


class ak_atap_maximum_payment(Variable):
    value_type = float
    entity = SPMUnit
    label = "Alaska ATAP maximum payment"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://www.akleg.gov/basis/aac.asp?media=print&secStart=7.45.523&secEnd=7.45.523",
        # PDF pages 2-3
        "http://dpaweb.hss.state.ak.us/POLICY/PDF/TA-Standards.pdf#page=2",
    )
    defined_for = StateCode.AK

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.ak.dpa.atap.payment
        unit_size = spm_unit("ak_atap_assistance_unit_size", period)
        # Both family tables add the same amount per member above size two.
        adult_included_payment = p.base + max_(unit_size - 2, 0) * p.additional_child
        return where(
            unit_size == 1,
            p.pregnant_woman,
            where(unit_size >= 2, adult_included_payment, 0),
        )
