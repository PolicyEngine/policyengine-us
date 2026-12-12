from policyengine_us.model_api import *


class meets_aca_pending_asylum_requirements(Variable):
    value_type = bool
    entity = Person
    definition_period = YEAR
    label = "Meets the Marketplace lawful presence requirements for pending asylum if applicable"
    reference = (
        "https://www.govinfo.gov/content/pkg/CFR-2025-title45-vol2/pdf/CFR-2025-title45-vol2-sec155-20.pdf#page=3",
    )

    def formula(person, period, parameters):
        status = person("immigration_status", period)
        applicant = status == status.possible_values.ASYLUM_APPLICANT
        authorized = person("has_asylum_application_employment_authorization", period)
        pending_days = person("asylum_application_pending_days", period)
        min_pending_days = parameters(
            period
        ).gov.aca.asylum_application_min_pending_days
        young_applicant = (person("age", period) < 14) & (
            pending_days >= min_pending_days
        )
        return ~applicant | authorized | young_applicant
