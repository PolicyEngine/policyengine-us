from policyengine_us.model_api import *


class wa_rca_countable_for_snap(Variable):
    value_type = float
    entity = SPMUnit
    definition_period = MONTH
    label = "Washington Refugee Cash Assistance countable as SNAP unearned income"
    unit = USD
    defined_for = StateCode.WA
    reference = (
        "https://www.ecfr.gov/current/title-7/subtitle-B/chapter-II/subchapter-C/part-273/subpart-D/section-273.9#p-273.9(b)(2)(i)",
        "https://app.leg.wa.gov/wac/default.aspx?cite=388-450-0140",
    )

    def formula(spm_unit, period):
        grant = spm_unit("wa_rca", period)
        person = spm_unit.members
        recipient = person("wa_rca_immigration_window_eligible", period)
        recipient_count = spm_unit.sum(recipient)
        share = person("snap_income_counted_share", period)
        # Attribute the unit grant equally to members in the RCA window.
        recipient_share = spm_unit.sum(recipient * share) / max_(recipient_count, 1)
        # Prorate for remaining SNAP members when the recipients are identifiable.
        prorate = (recipient_count > 0) & (spm_unit("snap_unit_size", period) > 0)
        return grant * where(prorate, recipient_share, 1)
