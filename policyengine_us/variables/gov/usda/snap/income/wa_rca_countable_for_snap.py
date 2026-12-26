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
        # The model holds one grant for the unit. Split it equally among the
        # members it goes to: those who qualify for RCA, or, when an entered
        # grant comes without an entry date, those with an RCA status.
        may_receive = ~person("wa_rca_excluded_person", period)
        in_window = may_receive & person("wa_rca_immigration_window_eligible", period)
        has_status = may_receive & person("wa_rca_immigration_status_eligible", period)
        recipient = select(
            [
                spm_unit.project(spm_unit.any(in_window)),
                spm_unit.project(spm_unit.any(has_status)),
            ],
            [in_window, has_status],
            default=True,
        )
        # WAC 388-450-0140: count the share of a recipient who is ineligible
        # for SNAP as that person's other income counts, and nothing when
        # nobody in the unit is in the SNAP household.
        share = person("snap_income_counted_share", period)
        counted_share = spm_unit.sum(recipient * share) / spm_unit.sum(recipient)
        has_snap_member = spm_unit("snap_unit_size", period) > 0
        return grant * where(has_snap_member, counted_share, 0)
