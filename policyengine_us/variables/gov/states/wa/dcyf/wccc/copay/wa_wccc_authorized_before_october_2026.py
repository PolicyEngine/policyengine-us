from policyengine_us.model_api import *


class wa_wccc_authorized_before_october_2026(Variable):
    value_type = bool
    entity = SPMUnit
    definition_period = MONTH
    defined_for = StateCode.WA
    label = "Current Washington WCCC authorization began before October 2026"
    documentation = (
        "A blank means no. A family that was already authorized on October 1, "
        "2026 answers yes until it reapplies, and no from that month on. With a "
        "yes, the family keeps the earlier copay schedule, and its copay "
        "doesn't rise when its pay does."
    )
    # ESSB 5752, section 7(2), printed page 9.
    reference = "https://lawfilesext.leg.wa.gov/biennium/2025-26/Pdf/Bills/Session%20Laws/Senate/5752-S.SL.pdf"
