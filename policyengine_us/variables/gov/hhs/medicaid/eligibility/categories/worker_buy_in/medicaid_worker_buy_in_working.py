from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.medicaid.eligibility.categories.worker_buy_in._worker_amounts import (
    worker_value,
)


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
        "In Minnesota report ongoing self-employment during a month "
        "without receipts. Wage employees need wages each month. "
        "In Virginia report current work if a new job precedes the first paycheck. "
        "In Wisconsin include verified in-kind or contract employment, "
        "qualifying self-employment and Health and Employment Counseling. "
        "Enter false for a paycheck received after the job ends."
    )
    reference = (
        "https://www.dmas.virginia.gov/media/4xfhxvvq/chapter-m03-covered-groups-requirements-10-1-26.pdf#page=107",
        "https://hcopub.dhs.state.mn.us/epm/2_3_5_1_3.htm",
        "https://www.emhandbooks.wisconsin.gov/meh-ebd/policy_files/26/26.3.htm",
        "https://epm.azahcccs.gov/epmplus/Policy/Chapter_500_Non-Financial_Conditions_of_Eligibility/MA0510.htm",
        "https://prod-dphhs.mt.gov/assets/hcsd/mamanual/ABD201.6.pdf#page=2",
        "https://oepmanuals.dhhs.utah.gov/300_Medicaid_Programs/314_Medicaid_Work_Incentive_Program_%28MWI%29.htm",
        "https://www.law.cornell.edu/regulations/indiana/405-IAC-2-9-5",
    )

    def formula(person, period, parameters):
        return (
            worker_value(person, period, parameters, "medicaid_worker_buy_in_earnings")
            > 0
        )
