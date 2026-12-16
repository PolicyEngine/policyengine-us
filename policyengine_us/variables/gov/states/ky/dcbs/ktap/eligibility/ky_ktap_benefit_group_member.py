from policyengine_us.model_api import *


class ky_ktap_benefit_group_member(Variable):
    value_type = bool
    entity = Person
    label = "Included in the Kentucky K-TAP benefit group"
    definition_period = MONTH
    reference = (
        "https://apps.legislature.ky.gov/law/kar/downloads/docs/13743/document.engrossed.pdf#page=5",
        "https://apps.legislature.ky.gov/law/kar/downloads/docs/10140/document.engrossed.pdf#page=11",
    )
    defined_for = StateCode.KY

    def formula(person, period, parameters):
        # The SPM unit supplies the prospective group. An SSI recipient
        # is excluded from payment but may still meet the child requirement.
        receives_ssi = person("receives_ssi", period) | (person("ssi", period) > 0)
        return ~receives_ssi
