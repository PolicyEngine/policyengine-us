from policyengine_us.model_api import *


class pa_property_tax_or_rent_rebate_claimant_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Qualifying claimant for the Pennsylvania Property Tax/Rent Rebate"
    definition_period = YEAR
    defined_for = StateCode.PA
    # Taxpayer Relief Act, section 1303, definition of claimant
    reference = "https://www.legis.state.pa.us/WU01/LI/LI/US/HTM/2006/1/0001..HTM"

    def formula_2025_01_01(person, period, parameters):
        p = parameters(period).gov.states.pa.tax.property.property_tax_or_rent_rebate
        head_or_spouse = person("is_tax_unit_head_or_spouse", period)
        age = person("age", period.this_year)
        age_eligible = person.tax_unit.any(head_or_spouse & (age >= p.age_threshold))
        filing_status = person.tax_unit("filing_status", period)
        widowed = person("is_surviving_spouse", period) | (
            filing_status == filing_status.possible_values.SURVIVING_SPOUSE
        )
        widow_eligible = (age >= p.widow_age_threshold) & widowed
        disabled_eligible = (age >= p.disability_age_threshold) & person(
            "is_permanently_and_totally_disabled", period
        )
        return head_or_spouse & (age_eligible | widow_eligible | disabled_eligible)
