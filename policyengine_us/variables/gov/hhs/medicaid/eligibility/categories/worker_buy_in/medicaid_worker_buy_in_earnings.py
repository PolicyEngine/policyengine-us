from policyengine_us.model_api import *


class medicaid_worker_buy_in_earnings(Variable):
    entity = Person
    value_type = float
    label = "Current monthly earnings for the Medicaid worker buy-in"
    definition_period = MONTH
    unit = USD
    documentation = (
        "Report verified compensation and net self-employment for the coverage "
        "month when annual earnings are uneven. The default treats positive "
        "earnings as documented employment."
    )
    reference = (
        "https://www.medicaid.gov/medicaid/long-term-services-supports/medicaid-employment-initiatives/ticket-work",
        "https://prod-dphhs.mt.gov/assets/hcsd/mamanual/ABD201.6.pdf#page=2",
    )

    def formula(person, period, parameters):
        wages = add(person, period, ["ssi_earned_income", "farm_operations_income"])
        partnership = person("partnership_self_employment_net_earnings", period)
        montana = person.household("state_code", period.this_year) == StateCode.MT
        # Montana ABD 201-6 treats partnership distributions as unearned.
        return max_(wages + where(montana, 0, partnership), 0)
