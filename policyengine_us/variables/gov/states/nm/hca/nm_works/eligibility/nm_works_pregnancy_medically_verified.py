from policyengine_us.model_api import *


class nm_works_pregnancy_medically_verified(Variable):
    value_type = bool
    entity = Person
    label = "Pregnancy medically verified for New Mexico Works"
    definition_period = MONTH
    defined_for = StateCode.NM
    documentation = (
        "Whether a medical report verifies the pregnancy for this month's "
        "determination. From July 2024 a pregnant applicant without a child at "
        "home gets New Mexico Works only if this, nm_works_unborn_child_eligible "
        "and a current_pregnancy_month of 7 or more are entered for the month "
        "beside is_pregnant."
    )
    reference = "https://www.srca.nm.gov/parts/title08/08.102.0400.html"
