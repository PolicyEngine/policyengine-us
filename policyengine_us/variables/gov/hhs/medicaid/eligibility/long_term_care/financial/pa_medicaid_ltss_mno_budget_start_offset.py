from policyengine_us.model_api import *


class pa_medicaid_ltss_mno_budget_start_offset(Variable):
    value_type = int
    entity = Person
    label = "Pennsylvania MNO spenddown budget start offset in months"
    definition_period = MONTH
    default_value = 0
    documentation = (
        "Number of calendar months before the evaluated period that the "
        "applicant's Pennsylvania Medically Needy Only (MNO) spenddown budget "
        "period began (62 P.S. § 442.1; 55 Pa. Code §§ 181.1, 181.14). "
        "Default 0 means the evaluated period is month 1 of the budget period "
        "(e.g., July of a July-December six-month budget). Set to 1 when "
        "evaluating month 2 (August of that same July-December budget), 2 for "
        "month 3, or 3 when evaluating the application month of a combined "
        "3-month retroactive plus 6-month prospective budget. A monthly "
        "formula resets this input to 0 in unspecified months."
    )
    reference = (
        "https://www.legis.state.pa.us/WU01/LI/LI/US/HTM/1967/0/0021.004.000.042.001..HTM",
        "https://www.pacodeandbulletin.gov/secure/pacode/data/055/chapter181/s181.1.html",
        "https://www.pacodeandbulletin.gov/secure/pacode/data/055/chapter181/s181.14.html",
    )

    def formula(person, period, parameters):
        return 0
