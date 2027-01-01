from policyengine_us.model_api import *


class wa_rca_ssi_authorized(Variable):
    value_type = bool
    entity = Person
    label = "SSI benefits authorized for Washington RCA"
    documentation = (
        "Whether SSI benefits have been authorized by the benefit month. A "
        "person who reports receiving SSI has been authorized. RCA continues "
        "while an SSI application is pending, so an amount in ssi doesn't count "
        "by itself: enter receives_ssi for somebody on SSI."
    )
    definition_period = MONTH
    defined_for = StateCode.WA
    reference = (
        "https://app.leg.wa.gov/WAC/default.aspx?cite=388-466-0120",
        "https://www.ecfr.gov/current/title-45/subtitle-B/chapter-IV/part-400/subpart-E/section-400.51",
    )

    def formula(person, period, parameters):
        return person("receives_ssi", period)
