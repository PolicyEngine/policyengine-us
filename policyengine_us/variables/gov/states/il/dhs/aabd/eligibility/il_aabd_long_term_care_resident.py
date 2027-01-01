from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.age.age_in_month import (
    each_age_in_month,
)


class il_aabd_long_term_care_resident(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    label = "Long-term care facility resident for Illinois AABD cash"
    documentation = (
        "For a child under 18 in the month, only is_in_medicaid_facility or "
        "medicaid_ltss_setting of INSTITUTIONAL indicates long-term care. "
        "For adults, ssi_lives_in_medical_treatment_facility or the SSI "
        "medical treatment facility arrangement also counts. For children "
        "either SSI entry alone indicates a hospital stay. "
        "The long-term care standard starts with the first full month, "
        "so leave the month of admission out. Sheltered care in a county "
        "facility has its own standard and doesn't count here."
    )
    reference = (
        "https://www.law.cornell.edu/regulations/illinois/Ill-Admin-Code-tit-89-SS-113.247",
        "https://www.law.cornell.edu/regulations/illinois/Ill-Admin-Code-tit-89-SS-113.253",
        "https://www.dhs.state.il.us/page.aspx?item=15948",
        # WAG 15-06-03-b dates the standard to the first full month.
        "https://www.dhs.state.il.us/page.aspx?item=16520",
    )
    defined_for = StateCode.IL

    def formula(person, period, parameters):
        setting = person("medicaid_ltss_setting", period)
        arrangement = person("ssi_federal_living_arrangement", period)
        adult = each_age_in_month(person, period) >= 18
        ssi_facility = person("ssi_lives_in_medical_treatment_facility", period) | (
            arrangement == arrangement.possible_values.MEDICAL_TREATMENT_FACILITY
        )
        resident = (
            person("is_in_medicaid_facility", period)
            | (setting == setting.possible_values.INSTITUTIONAL)
            | (adult & ssi_facility)
        )
        return resident & ~person("il_aabd_county_sheltered_care", period)
