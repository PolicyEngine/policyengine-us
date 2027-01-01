from policyengine_us.model_api import *


class ga_caps_eligible_child(Variable):
    value_type = bool
    entity = Person
    label = "Eligible child for Georgia CAPS"
    definition_period = MONTH
    defined_for = StateCode.GA
    reference = (
        "https://caps.decal.ga.gov/assets/downloads/CAPS/0-CAPS_Policy-Manual.pdf#page=29",
        "https://caps.decal.ga.gov/assets/downloads/CAPS/0-CAPS_Policy-Manual.pdf#page=30",
        "https://www.decal.ga.gov/documents/attachments/CCDFStatePlan25-27.pdf#page=17",
    )

    def formula(person, period, parameters):
        immigration_eligible = person(
            "is_ccdf_immigration_eligible_child", period.this_year
        )
        return person("ga_caps_age_eligible_child", period) & immigration_eligible
