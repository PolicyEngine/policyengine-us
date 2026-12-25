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
        "Supply the authorized billing category when known. Otherwise, "
        "use age and, at 60-71 months, enrollment in kindergarten or above."
    )
    reference = (
        "https://dese.ade.arkansas.gov/Files/CCDF_Program_Participant_Agreement_11.03.25_OEC.pdf#page=4",
        "https://dese.ade.arkansas.gov/Files/CCDF_Program_Participant_Agreement_8.21.2024_OEC.pdf#page=4",
        "https://dese.ade.arkansas.gov/Files/2025-2027_CCDF_State_Plan_Final_4.26.24.1REV_OEC.pdf#page=64",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.ar.ade.oec.sra.rates.age_category_months
        age_months = person("age", period.this_year) * MONTHS_IN_YEAR
        category = p.calc(age_months)
        # CCDF Agreement II.C overlaps at 60-71 months. State Plan 5.2.1
        # defines school age as kindergarten and above.
        preschool_end = p.thresholds[-1]
        in_overlap = (category == ArSraAgeCategory.SCHOOL_AGED.index) & (
            age_months < preschool_end
        )
        in_school = person("is_in_k12_school", period.this_year)
        return where(
            in_overlap & ~in_school, ArSraAgeCategory.PRESCHOOL.index, category
        )
