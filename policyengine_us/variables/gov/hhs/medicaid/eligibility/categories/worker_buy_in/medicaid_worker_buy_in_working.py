from policyengine_us.model_api import *


class medicaid_worker_buy_in_working(Variable):
    entity = Person
    value_type = bool
    label = "Working in verified employment for the Medicaid buy-in"
    definition_period = MONTH
    documentation = (
        "Report current work in Arizona, Montana and Utah when earnings arrive "
        "later, after a job ends, or before self-employment is profitable. "
        "For both Indiana MEDWorks groups, report ongoing employment or "
        "self-employment. "
        "Enter false for a paycheck received after the job ends."
    )
    reference = (
        "https://epm.azahcccs.gov/epmplus/Policy/Chapter_500_Non-Financial_Conditions_of_Eligibility/MA0510.htm",
        "https://prod-dphhs.mt.gov/assets/hcsd/mamanual/ABD201.6.pdf#page=2",
        "https://oepmanuals.dhhs.utah.gov/300_Medicaid_Programs/314_Medicaid_Work_Incentive_Program_%28MWI%29.htm",
        "https://www.law.cornell.edu/regulations/indiana/405-IAC-2-9-5",
    )

    def formula(person, period, parameters):
        return person("medicaid_worker_buy_in_earnings", period) > 0
