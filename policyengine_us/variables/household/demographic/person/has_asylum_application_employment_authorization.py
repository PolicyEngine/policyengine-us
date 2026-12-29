from policyengine_us.model_api import *


class has_asylum_application_employment_authorization(Variable):
    value_type = bool
    entity = Person
    definition_period = YEAR
    label = "Has employment authorization based on a pending asylum application"
    documentation = (
        "Whether the person has been granted asylum-based employment "
        "authorization and holds it at the start of the year."
    )
    reference = (
        "https://www.govinfo.gov/content/pkg/CFR-2025-title8-vol1/pdf/CFR-2025-title8-vol1-sec274a-12.pdf#page=8",
    )
