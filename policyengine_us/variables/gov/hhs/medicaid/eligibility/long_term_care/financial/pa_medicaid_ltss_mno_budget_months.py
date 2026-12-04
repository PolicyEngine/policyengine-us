from policyengine_us.model_api import *


class pa_medicaid_ltss_mno_budget_months(Variable):
    value_type = int
    entity = Person
    label = "Pennsylvania MNO spenddown budget length in months"
    definition_period = MONTH
    default_value = 6
    documentation = (
        "Total length in calendar months of the applicant's Pennsylvania "
        "Medically Needy Only (MNO) spenddown budget period (62 P.S. § 442.1; "
        "55 Pa. Code §§ 181.1, 181.14). Defaults to 6 for the standard "
        "six-month prospective spenddown period, and supports shorter partial "
        "periods (1-5 months) or combined retroactive plus prospective "
        "periods (up to 9 months, e.g., 3 retroactive + 6 prospective). A "
        "monthly formula resets this input to 6 in unspecified months."
    )
    reference = (
        "https://www.legis.state.pa.us/WU01/LI/LI/US/HTM/1967/0/0021.004.000.042.001..HTM",
        "https://www.pacodeandbulletin.gov/secure/pacode/data/055/chapter181/s181.1.html",
        "https://www.pacodeandbulletin.gov/secure/pacode/data/055/chapter181/s181.14.html",
    )

    def formula(person, period, parameters):
        return 6
