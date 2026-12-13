from policyengine_us.model_api import *


class medicaid_ltss_is_temporary_hospitalization_from_nursing_facility(Variable):
    value_type = bool
    entity = Person
    label = "Hospitalized temporarily from a qualifying nursing facility"
    definition_period = MONTH
    default_value = False
    documentation = (
        "True when a hospitalized applicant (medicaid_ltss_is_hospital_inpatient=True) "
        "entered the acute-care hospital directly from a qualifying nursing "
        "facility (including Medicaid nursing-facility bed-hold stays or "
        "transfers while an initial nursing-facility determination is pending) "
        "rather than applying for acute-only hospital coverage from the "
        "community. Under Arizona AHCCCS MA521.C, the pre-hospital nursing-"
        "facility living arrangement continues regardless of initial vs "
        "continuing determination status. Under Tennessee CHOICES Group 1 "
        "(TennCare Institutional Medicaid Policy 115.015; Guide to Patient "
        "Liability for NF Services p. 5) and New Mexico 8.312.2.16 NMAC, "
        "temporary hospitalization of a nursing-facility resident preserves "
        "nursing-facility rules (retaining Tennessee QIT eligibility and "
        "retaining the 42 USC 1396p(f) home-equity bar rather than treating "
        "the stay as acute-only hospital coverage). Defaults to False each month."
    )
    reference = (
        "https://epm.azahcccs.gov/epmplus/Policy/Chapter_500_Non-Financial_Conditions_of_Eligibility/521_Living_Arrangements/C_Hospitals.htm",
        "https://www.tn.gov/content/dam/tn/tenncare/documents/InstitutionalMedicaid.pdf#page=3",
        "https://www.tn.gov/content/dam/tn/tenncare/documents/GuidePLNFServices.pdf#page=5",
        "https://www.srca.nm.gov/parts/title08/08.312.0002.html",
    )

    def formula(person, period, parameters):
        return False
