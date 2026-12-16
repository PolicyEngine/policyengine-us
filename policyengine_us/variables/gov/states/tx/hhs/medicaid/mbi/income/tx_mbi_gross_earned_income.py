from policyengine_us.model_api import *


class tx_mbi_gross_earned_income(Variable):
    value_type = float
    entity = Person
    label = "Texas Medicaid Buy-In gross wages and net self-employment earnings"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.TX
    reference = (
        "https://fhb.hhs.texas.gov/handbooks/medicaid-elderly-people-disabilities-handbook/e-3100-types-earned-income",
        "https://fhb.hhs.texas.gov/handbooks/medicaid-elderly-people-disabilities-handbook/m-5100-income-verification",
        "https://www.law.cornell.edu/regulations/texas/1-Tex-Admin-Code-SS-360-111",
    )
    # E-3120 and E-3130 also count partnership and farm earnings. The
    # applicant can report current monthly earnings instead of annual flows.
    adds = [
        "ssi_earned_income",
        "farm_operations_income",
        "partnership_self_employment_net_earnings",
    ]
