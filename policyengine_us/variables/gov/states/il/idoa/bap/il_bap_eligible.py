from policyengine_us.model_api import *


class il_bap_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Eligible person for the Illinois Chicago Department of Aging Benefit Access Program (BAP)"
    definition_period = YEAR
    defined_for = StateCode.IL
    reference = "https://ilaging.illinois.gov/benefitsaccess.html"

    def formula(person, period, parameters):
        p = parameters(period).gov.states.il.idoa.bap
        age = person("age", period)

        senior = age >= p.senior_age_threshold
        income = person("adjusted_gross_income_person", period)
        # Household income leaves out a qualified additional resident's income
        # (320 ILCS 25/3.06). The person still counts in the size (25/3.05).
        additional_resident = person("is_il_bap_qualified_additional_resident", period)
        household_income = person.spm_unit.sum(income * ~additional_resident)
        size = person.spm_unit("spm_unit_size", period)
        capped_size = min_(size, 3)
        income_limit = p.income_limit[capped_size]
        # 320 ILCS 25/4(a-5) requires income strictly below the limit.
        income_eligible = household_income < income_limit
        eligible_senior = senior & income_eligible

        disabled = person("is_permanently_and_totally_disabled", period)
        disabled_age = age >= p.disabled
        eligible_disabled = disabled & disabled_age & income_eligible

        # An additional resident files no separate claim (25/3.05a).
        return (eligible_senior | eligible_disabled) & ~additional_resident
