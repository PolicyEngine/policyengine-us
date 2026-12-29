from policyengine_us.model_api import *


class is_asylum_applicant_without_lawful_presence(Variable):
    value_type = bool
    entity = Person
    definition_period = YEAR
    label = "Has a pending asylum application and is not lawfully present"
    documentation = (
        "Whether a person with a pending asylum application fails the lawful "
        "presence test for Medicaid and CHIP: no work permit based on the "
        "application, and not a child under 14 whose application has been "
        "pending for 180 days. State programs that cover undocumented "
        "residents cover these applicants too."
    )
    reference = (
        "https://downloads.cms.gov/cmsgov/archived-downloads/smdl/downloads/sho10006.pdf#page=3",
    )

    def formula(person, period, parameters):
        status = person("immigration_status", period)
        applicant = status == status.possible_values.ASYLUM_APPLICANT
        return applicant & ~person(
            "has_medicaid_lawfully_residing_immigration_status", period
        )
