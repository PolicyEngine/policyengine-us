from policyengine_us.model_api import *


class is_tafdc_caretaker_only_first_cousin_once_removed(Variable):
    value_type = bool
    entity = Person
    label = "Only TAFDC caretaker relationship is through a first cousin once removed"
    definition_period = YEAR
    reference = (
        "https://malegislature.gov/Laws/GeneralLaws/PartI/TitleXVII/Chapter118/Section1"
    )
    documentation = (
        "Set for a dependent if the only qualifying relationship to the head "
        "or spouse under 106 CMR 703.310 is through a first cousin once removed."
    )
    defined_for = StateCode.MA
