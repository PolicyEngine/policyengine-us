from policyengine_us.model_api import *


class is_working_disabled_buy_in_for_medicaid(Variable):
    value_type = bool
    entity = Person
    label = "Working disabled Medicaid Buy-In"
    documentation = (
        "Qualifies for a state Buy-In in at least one month of the year, "
        "before any decision to purchase coverage."
    )
    definition_period = YEAR
    reference = (
        "https://www.nysenate.gov/legislation/laws/SOS/366",
        "https://www.law.cornell.edu/regulations/texas/1-Tex-Admin-Code-SS-360-111",
        "https://www.dhcs.ca.gov/services/working-disabled-program/",
        "https://hfs.illinois.gov/medicalprograms/hbwd.html",
        "https://medicaid.ms.gov/medicaid-coverage/who-qualifies-for-coverage/working-disabled/",
    )

    def formula(person, period, parameters):
        return np.logical_or.reduce(
            [
                person("is_working_disabled_buy_in_for_medicaid_monthly", month)
                for month in period.get_subperiods(MONTH)
            ]
        )
