from policyengine_us.model_api import *


class az_medicaid_worker_tribal_proof_date(Variable):
    entity = Person
    value_type = date
    definition_period = ETERNITY
    default_value = date.min
    label = "Date Arizona received qualifying tribal proof for Freedom to Work"
    documentation = (
        "Report when qualifying documentation for the worker or their parent "
        "or grandparent was provided. Proof received after approval waives "
        "premiums beginning the next month."
    )
    reference = "https://epm.azahcccs.gov/EligibilityPolicyManual/Policy/Chapter_1200_Customer_Costs/1203_AHCCCS_Freedom_to_Work_%28FTW%29_Premiums/A_General_Information_About_FTW_Premiums.htm"
