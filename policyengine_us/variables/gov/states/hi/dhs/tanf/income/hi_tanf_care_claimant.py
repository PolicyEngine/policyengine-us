from policyengine_us.model_api import *


class hi_tanf_care_claimant(Variable):
    value_type = bool
    entity = Person
    label = "Applicant claiming the Hawaii TANF adult care deduction"
    documentation = "Identify the adult applicant whose hours determine the care cap."
    definition_period = MONTH
    reference = "https://humanservices.hawaii.gov/wp-content/uploads/2024/12/Hawaii_TANF_State_Plan_Signed_Certified-Eff_20231001.pdf#page=20"
    defined_for = StateCode.HI
