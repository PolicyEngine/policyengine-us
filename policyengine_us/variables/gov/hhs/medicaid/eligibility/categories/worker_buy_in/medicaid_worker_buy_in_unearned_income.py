from policyengine_us.model_api import *


class medicaid_worker_buy_in_unearned_income(Variable):
    entity = Person
    value_type = float
    label = "Monthly unearned income considered for Medicaid worker buy-in"
    definition_period = MONTH
    unit = USD
    documentation = (
        "Report the state amount before the general exclusion. Unspecified "
        "months use annual SSI-source income divided by twelve."
    )
    reference = (
        "https://www.medicaid.gov/medicaid/long-term-services-supports/medicaid-employment-initiatives/ticket-work",
        "https://prod-dphhs.mt.gov/assets/hcsd/mamanual/ABD201.6.pdf#page=2",
    )

    def formula(person, period, parameters):
        income = person("ssi_unearned_income", period)
        montana = person.household("state_code", period.this_year) == StateCode.MT
        if montana.any():
            partnership = person("partnership_self_employment_net_earnings", period)
            income = income + where(montana, max_(partnership, 0), 0)
        return max_(income, 0)
