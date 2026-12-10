from policyengine_us.model_api import *


class ArSraAgeCategory(Enum):
    INFANT = "Infant"
    TODDLER = "Toddler"
    PRESCHOOL = "Preschool"
    SCHOOL_AGED = "School-Aged"


class ar_sra_age_category(Variable):
    value_type = Enum
    entity = Person
    possible_values = ArSraAgeCategory
    default_value = ArSraAgeCategory.INFANT
    definition_period = MONTH
    defined_for = StateCode.AR
    label = "Arkansas SRA child age category"
    documentation = (
        "Supply the authorized billing category when known. PolicyEngine "
        "otherwise estimates the category from age."
    )
    reference = (
        "https://dese.ade.arkansas.gov/Files/CCDF_Program_Participant_Agreement_11.03.25_OEC.pdf#page=4",
        "https://dese.ade.arkansas.gov/Files/CCDF_Program_Participant_Agreement_8.21.2024_OEC.pdf#page=4",
    )

    def formula(person, period, parameters):
        # School-age billing starts at 60 months under CCDF Agreement II.C.
        # A supplied billing category takes precedence in overlapping ages.
        p = parameters(period).gov.states.ar.ade.oec.sra.rates.age_category_months
        age_months = person("age", period.this_year) * MONTHS_IN_YEAR
        return p.calc(age_months)
