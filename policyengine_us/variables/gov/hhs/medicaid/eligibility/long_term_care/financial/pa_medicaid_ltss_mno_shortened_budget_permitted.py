from policyengine_us.model_api import *


class pa_medicaid_ltss_mno_shortened_budget_permitted(Variable):
    value_type = bool
    entity = Person
    label = "Pennsylvania MNO shortened spenddown budget permitted"
    definition_period = MONTH
    default_value = False
    documentation = (
        "True only when a Pennsylvania Medically Needy Only (MNO) applicant "
        "qualifies for a shortened spenddown budget period of fewer than 6 "
        "months (for example, due to death during the budget period under "
        "62 P.S. § 442.1(c) and 55 Pa. Code § 181.1(b)). Defaults to False so "
        "living applicants are always evaluated over the mandatory 6-month "
        "budget period. A monthly formula resets this flag to False in "
        "unspecified months."
    )
    reference = (
        "https://www.legis.state.pa.us/WU01/LI/LI/US/HTM/1967/0/0021.004.000.042.001..HTM",
        "https://www.pacodeandbulletin.gov/secure/pacode/data/055/chapter181/s181.1.html",
    )

    def formula(person, period, parameters):
        return False
