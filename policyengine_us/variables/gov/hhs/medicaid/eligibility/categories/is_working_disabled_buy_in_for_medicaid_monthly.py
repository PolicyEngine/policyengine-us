from policyengine_us.model_api import *


class is_working_disabled_buy_in_for_medicaid_monthly(Variable):
    value_type = bool
    entity = Person
    label = "Qualifies for a working disabled Medicaid Buy-In this month"
    definition_period = MONTH
    reference = (
        "https://www.dhcs.ca.gov/services/working-disabled-program/",
        "https://hfs.illinois.gov/medicalprograms/hbwd.html",
        "https://medicaid.ms.gov/medicaid-coverage/who-qualifies-for-coverage/working-disabled/",
    )

    def formula(person, period, parameters):
        return (
            person("ca_wdp_eligible", period.this_year)
            | person("il_hbwd_eligible", period)
            | person("ms_wd_eligible", period)
        )
