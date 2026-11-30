from policyengine_us.model_api import *


class ma_tafdc_eligible_dependent(Variable):
    value_type = bool
    entity = Person
    label = "Eligible dependent for the Massachusetts Temporary Assistance for Families with Dependent Children (TAFDC)"
    definition_period = YEAR
    # PDF pages 81, 85
    reference = "https://www.mass.gov/doc/chapter-703-nonfinancial-eligibility-0/download#page=81"
    defined_for = StateCode.MA

    def formula(person, period, parameters):
        age = person("age", period)
        dependent = person("is_tax_unit_dependent", period)

        age_limit = person("ma_tafdc_age_limit", period)
        return dependent & (age < age_limit)

    def formula_2018_03(person, period, parameters):
        eligible_by_age_and_dependency = ma_tafdc_eligible_dependent.formula(
            person, period, parameters
        )
        related = person("is_tafdc_related_to_head_or_spouse", period)
        return eligible_by_age_and_dependency & related
