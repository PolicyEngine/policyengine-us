from policyengine_us.model_api import *


class ma_tafdc_caretaker_relationship_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Person meets the statutory TAFDC caretaker relationship test"
    definition_period = YEAR
    reference = (
        "https://malegislature.gov/Laws/GeneralLaws/PartI/TitleXVII/Chapter118/Section1"
    )
    defined_for = StateCode.MA

    def formula(person, period, parameters):
        related = person("is_tafdc_related_to_head_or_spouse", period)
        distant_cousin = person(
            "is_tafdc_caretaker_only_first_cousin_once_removed", period
        )
        return related & ~distant_cousin
