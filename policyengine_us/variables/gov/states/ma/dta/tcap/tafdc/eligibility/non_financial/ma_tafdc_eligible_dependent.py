from policyengine_us.model_api import *


class ma_tafdc_eligible_dependent(Variable):
    value_type = bool
    entity = Person
    label = "Eligible dependent for the Massachusetts Temporary Assistance for Families with Dependent Children (TAFDC)"
    definition_period = YEAR
    # Regulation PDF pages 81, 85
    reference = (
        "https://www.mass.gov/doc/chapter-703-nonfinancial-eligibility-0/download#page=81",
        "https://malegislature.gov/Laws/GeneralLaws/PartI/TitleXVII/Chapter118/Section1",
    )
    defined_for = StateCode.MA

    def formula(person, period, parameters):
        age = person("age", period)
        dependent = person("is_tax_unit_dependent", period)

        age_limit = person("ma_tafdc_age_limit", period)
        related = person("ma_tafdc_caretaker_relationship_eligible", period)
        return dependent & (age < age_limit) & related
