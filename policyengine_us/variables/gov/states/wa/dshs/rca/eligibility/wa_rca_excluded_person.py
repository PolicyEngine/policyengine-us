from policyengine_us.model_api import *


class wa_rca_excluded_person(Variable):
    value_type = bool
    entity = Person
    label = "Excluded from Washington RCA as a student or SSI recipient"
    definition_period = MONTH
    defined_for = StateCode.WA
    reference = (
        "https://app.leg.wa.gov/wac/default.aspx?cite=388-400-0030",
        "https://app.leg.wa.gov/wac/default.aspx?cite=388-466-0120",
    )

    def formula(person, period, parameters):
        full_time_student = person("wa_rca_is_full_time_college_student", period)
        approved_education = person("wa_rca_has_approved_education", period)
        ssi_authorized = person("wa_rca_ssi_authorized", period)
        return (full_time_student & ~approved_education) | ssi_authorized
