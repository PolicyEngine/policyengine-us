from policyengine_us.model_api import *


class wa_rca_recipient(Variable):
    value_type = bool
    entity = Person
    label = "Washington Refugee Cash Assistance goes to this person"
    definition_period = MONTH
    defined_for = StateCode.WA
    reference = (
        "https://app.leg.wa.gov/wac/default.aspx?cite=388-400-0030",
        "https://app.leg.wa.gov/wac/default.aspx?cite=388-466-0120",
    )

    def formula(person, period, parameters):
        # The grant goes to those who qualify for RCA, or, when an entered
        # grant comes without an entry date, to those with an RCA status.
        spm_unit = person.spm_unit
        show_all = spm_unit("wa_show_all_cash_assistance_programs", period)
        may_receive = ~person("wa_rca_excluded_person", period)
        in_window = may_receive & (
            person("wa_rca_immigration_window_eligible", period) | show_all
        )
        has_status = may_receive & person("wa_rca_immigration_status_eligible", period)
        return select(
            [spm_unit.any(in_window), spm_unit.any(has_status)],
            [in_window, has_status],
            default=True,
        )
