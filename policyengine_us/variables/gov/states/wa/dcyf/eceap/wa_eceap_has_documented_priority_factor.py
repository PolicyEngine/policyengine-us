from policyengine_us.model_api import *


class wa_eceap_has_documented_priority_factor(Variable):
    value_type = bool
    entity = Person
    label = "Has a qualifying documented priority factor for Washington ECEAP"
    definition_period = MONTH
    set_input = set_input_dispatch_by_period
    documentation = (
        "Whether this child has a criterion that qualifies for expanded ECEAP "
        "enrollment under the DCYF priority rules applicable at application. "
        "Examples include limited English, a parent requiring an interpreter, "
        "a diagnosed developmental delay without an IEP or a screening referral "
        "for evaluation, qualifying migrant or seasonal work, or a single parent. "
        "Additional prioritization points alone do not meet this criterion."
    )
    reference = (
        "https://app.leg.wa.gov/RCW/default.aspx?cite=43.216.512",
        "https://app.leg.wa.gov/WAC/default.aspx?cite=110-425-0085",
        # PDF pages 2, 5, 9-10.
        "https://www.dcyf.wa.gov/sites/default/files/forms/05-006.pdf#page=2",
        "https://www.dcyf.wa.gov/sites/default/files/pdf/eceap/2026-27-ECEAP-Priority-Points.pdf#page=1",
    )
