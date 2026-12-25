from policyengine_us.model_api import *


class medicaid_ltss_is_temporary_hospitalization_from_hospital_ltc_bed(Variable):
    value_type = bool
    entity = Person
    label = "Temporarily hospitalized from a qualifying hospital LTC bed"
    definition_period = MONTH
    default_value = False
    documentation = (
        "True when a hospitalized Medicaid LTSS applicant entered the acute "
        "care hospital directly from a qualifying long-term care bed in a "
        "hospital. Under AHCCCS EPM MA521.C, Arizona evaluates an acute-care "
        "hospital stay using the living arrangement immediately before acute "
        "admission and treats a qualifying hospital long-term care bed as an "
        "institutional long-term care setting."
    )
    reference = (
        "https://epm.azahcccs.gov/epmplus/Policy/Chapter_500_Non-Financial_Conditions_of_Eligibility/521_Living_Arrangements/C_Hospitals.htm",
        "https://www.law.cornell.edu/regulations/arizona/Ariz-Admin-Code-SS-R9-28-406",
    )

    def formula(person, period, parameters):
        # A formula stops a one-month hospital-LTC-bed transfer flag from carrying into later admissions.
        return False
