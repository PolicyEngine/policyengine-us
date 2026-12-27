from policyengine_us.model_api import *


class medicaid_ltss_is_temporary_hospitalization_from_hospice(Variable):
    value_type = bool
    entity = Person
    label = "Hospitalized temporarily from a qualifying hospice setting"
    definition_period = MONTH
    default_value = False
    documentation = (
        "True when a hospitalized applicant (medicaid_ltss_is_hospital_inpatient=True) "
        "entered the acute-care hospital directly from a qualifying ALTCS hospice "
        "living arrangement rather than applying for acute-only hospital coverage "
        "from the community. Under Arizona AHCCCS MA521.C and A.A.C. R9-28-406, "
        "the living arrangement immediately before entering the hospital continues "
        "for eligibility and share-of-cost determinations. Defaults to False each month."
    )
    reference = (
        "https://epm.azahcccs.gov/epmplus/Policy/Chapter_500_Non-Financial_Conditions_of_Eligibility/521_Living_Arrangements/C_Hospitals.htm",
        "https://apps.azsos.gov/public_services/Title_09/9-28.pdf#page=23",
    )

    def formula(person, period, parameters):
        return False
