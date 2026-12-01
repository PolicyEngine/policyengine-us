from policyengine_us.model_api import *


class ne_child_care_subsidy_verified_nontraditional_hours(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    label = "Verified need for Nebraska child care during nontraditional hours"
    documentation = "The family needs care for this child during verified overnight or weekend hours under 392 NAC 2-014.01(B)."
    defined_for = StateCode.NE
    reference = (
        "https://rules.nebraska.gov/api/fileStorage/GetAsByteArray/title-pdfs/Title_392.pdf/180#page=17",
    )
