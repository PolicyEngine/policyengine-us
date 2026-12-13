from policyengine_us.model_api import *


class medicaid_ltss_is_temporary_hospitalization_from_imd(Variable):
    value_type = bool
    entity = Person
    label = "Hospitalized temporarily from a qualifying IMD"
    definition_period = MONTH
    default_value = False
    documentation = (
        "True when a hospitalized applicant (medicaid_ltss_is_hospital_inpatient=True) "
        "entered the acute-care hospital directly from an institution for mental "
        "diseases (IMD) rather than applying for acute-only hospital coverage from "
        "the community. Under Arizona AHCCCS MA521.C, A.A.C. R9-28-406, and the "
        "federal IMD age rule (42 U.S.C. § 1396d(a)(B) and § 1396d(h)(1)(C)), only "
        "age-eligible IMD residents — under age 21, age 21 who were receiving "
        "qualifying inpatient psychiatric services immediately before turning 21 "
        "and continue to require them (ending when those services are no longer "
        "required or at age 22, whichever is earlier; callers must set BOTH "
        "medicaid_ltss_is_temporary_hospitalization_from_imd=True and "
        "az_medicaid_ltss_imd_continuing_from_before_age_21=True), or age 65 "
        "and older — retain the pre-hospital institutional living arrangement "
        "during temporary acute hospitalization. Defaults to False each month."
    )
    reference = (
        "https://epm.azahcccs.gov/epmplus/Policy/Chapter_500_Non-Financial_Conditions_of_Eligibility/521_Living_Arrangements/C_Hospitals.htm",
        "https://apps.azsos.gov/public_services/Title_09/9-28.pdf#page=23",
        "https://www.law.cornell.edu/uscode/text/42/1396d",
    )

    def formula(person, period, parameters):
        return False
