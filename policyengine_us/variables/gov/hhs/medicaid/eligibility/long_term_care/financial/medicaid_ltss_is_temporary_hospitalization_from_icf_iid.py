from policyengine_us.model_api import *


class medicaid_ltss_is_temporary_hospitalization_from_icf_iid(Variable):
    value_type = bool
    entity = Person
    label = "Hospitalized temporarily from a qualifying ICF/IID"
    definition_period = MONTH
    default_value = False
    documentation = (
        "True when a hospitalized applicant (medicaid_ltss_is_hospital_inpatient=True) "
        "entered the acute-care hospital directly from a qualifying intermediate "
        "care facility for individuals with intellectual disabilities (ICF/IID), "
        "including Medicaid ICF/IID bed-hold stays or transfers while an initial "
        "ICF/IID determination is pending, rather than applying for acute-only "
        "hospital coverage from the community. Under Arizona AHCCCS MA521.C, "
        "the pre-hospital ICF/IID living arrangement continues regardless of "
        "initial vs continuing determination status. Under Tennessee (TennCare "
        "MCO Statewide Contract p. 91; Policy 115.015) and New Mexico "
        "(8.313.2.20 NMAC), temporary hospitalization of an ICF/IID resident "
        "preserves ICF/IID rules (retaining Tennessee QIT eligibility and "
        "retaining the 42 USC 1396p(f) home-equity bar rather than treating "
        "the stay as acute-only hospital coverage). Defaults to False each month."
    )
    reference = (
        "https://epm.azahcccs.gov/epmplus/Policy/Chapter_500_Non-Financial_Conditions_of_Eligibility/521_Living_Arrangements/C_Hospitals.htm",
        "https://www.tn.gov/content/dam/tn/tenncare/documents/MCOStatewideContract.pdf#page=91",
        "https://www.srca.nm.gov/parts/title08/08.313.0002.html",
    )

    def formula(person, period, parameters):
        return False
