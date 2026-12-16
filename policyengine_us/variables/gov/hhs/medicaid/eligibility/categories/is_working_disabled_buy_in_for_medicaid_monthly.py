from policyengine_us.model_api import *


class is_working_disabled_buy_in_for_medicaid_monthly(Variable):
    value_type = bool
    entity = Person
    label = "Qualifies for a working disabled Medicaid Buy-In this month"
    definition_period = MONTH
    reference = (
        "https://www.nysenate.gov/legislation/laws/SOS/366",
        "https://www.law.cornell.edu/regulations/texas/1-Tex-Admin-Code-SS-360-111",
        "https://www.dhcs.ca.gov/services/working-disabled-program/",
        "https://hfs.illinois.gov/medicalprograms/hbwd.html",
        "https://medicaid.ms.gov/medicaid-coverage/who-qualifies-for-coverage/working-disabled/",
    )

    def formula(person, period, parameters):
        return (
            person("ca_wdp_eligible", period.this_year)
            | person("il_hbwd_eligible", period)
            | person("ms_wd_eligible", period)
            | person("tx_mbi_eligible", period)
            | person("ny_mbi_wpd_eligible", period)
            | person("medicaid_worker_buy_in_eligible", period)
        )
