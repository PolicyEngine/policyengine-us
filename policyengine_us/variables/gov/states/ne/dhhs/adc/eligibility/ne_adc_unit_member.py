from policyengine_us.model_api import *


class ne_adc_unit_member(Variable):
    value_type = bool
    entity = Person
    label = "Member of the Nebraska ADC assistance unit"
    definition_period = MONTH
    reference = "https://rules.nebraska.gov/api/fileStorage/GetAsByteArray/title-pdfs/Title_468.pdf/223"
    defined_for = StateCode.NE

    def formula(person, period, parameters):
        # 468 NAC 2-007.01 and 2-007.10.
        year = period.this_year
        family_member = person("ne_adc_caretaker", year) | person(
            "is_person_demographic_tanf_eligible", period
        )
        qualified = person("is_citizen_or_legal_immigrant", year)
        return family_member & qualified & (person("ssi", period) <= 0)
