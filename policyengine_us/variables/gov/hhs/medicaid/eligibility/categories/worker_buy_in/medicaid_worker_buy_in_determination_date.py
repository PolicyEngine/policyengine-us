from policyengine_us.model_api import *


class medicaid_worker_buy_in_determination_date(Variable):
    entity = Person
    value_type = date
    default_value = date.min
    label = "Date the state determined worker Medicaid eligibility"
    definition_period = ETERNITY
    documentation = "In Arizona, Colorado and Massachusetts report the determination date for the award, including any retroactive months. Where absent the initial month stands for approval."
    reference = (
        "https://epm.azahcccs.gov/EligibilityPolicyManual/Policy/Chapter_1200_Customer_Costs/1203_AHCCCS_Freedom_to_Work_%28FTW%29_Premiums/A_General_Information_About_FTW_Premiums.htm",
        "https://www.coloradosos.gov/CCR/GenerateRulePdf.do?ruleVersionId=12573#page=126",
        "https://www.law.cornell.edu/regulations/massachusetts/130-CMR-506-011",
    )
