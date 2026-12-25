from policyengine_us.model_api import *


class wa_rca_ssi_authorized(Variable):
    value_type = bool
    entity = Person
    label = "SSI benefits authorized for Washington RCA"
    documentation = (
        "Whether SSI benefits have been authorized by the benefit month. "
        "Enter false while an SSI application is pending."
    )
    definition_period = MONTH
    reference = (
        "https://app.leg.wa.gov/WAC/default.aspx?cite=388-466-0120",
        "https://www.ecfr.gov/current/title-45/subtitle-B/chapter-IV/part-400/subpart-E/section-400.51",
    )
