from policyengine_us.model_api import *


class id_retirement_benefits_deduction_eligible_person(Variable):
    value_type = bool
    entity = Person
    label = "Eligible person for the Idaho retirement benefits deduction"
    documentation = """
    Idaho Code 63-3022A(1)(a): a head or spouse who has attained age 65, or
    age 62 and is classified as disabled under 63-3022A(4). For public
    pensions the model uses the supplied Idaho classification or, absent
    that, is_disabled. An SSDI award or VA payment alone cannot identify a
    qualifying plan under Rule 130.01. Most federal pensions at ages 62 to
    64 are unlikely to meet the pre-1984 civil service requirement.
    """
    reference = "https://legislature.idaho.gov/statutesrules/idstat/title63/t63ch30/sect63-3022a/"
    definition_period = YEAR
    defined_for = StateCode.ID

    def formula(person, period, parameters):
        p = parameters(period).gov.states.id.tax.income.deductions.retirement_benefits

        classification = person(
            "id_retirement_benefits_disability_classification", period
        )
        values = classification.possible_values
        disabled = where(
            classification == values.UNSPECIFIED,
            person("is_disabled", period),
            classification == values.DISABLED,
        )
        age_threshold = where(
            disabled,
            p.age_eligibility.disabled,
            p.age_eligibility.main,
        )
        age_eligible = person("age", period) >= age_threshold

        head_or_spouse = person("is_tax_unit_head_or_spouse", period)

        return head_or_spouse & age_eligible
