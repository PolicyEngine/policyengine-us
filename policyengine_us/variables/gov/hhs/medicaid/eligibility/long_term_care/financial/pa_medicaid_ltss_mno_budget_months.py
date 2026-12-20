from policyengine_us.model_api import *


class pa_medicaid_ltss_mno_budget_months(Variable):
    value_type = int
    entity = Person
    label = "Pennsylvania MNO spenddown budget length in months"
    definition_period = MONTH
    default_value = 6
    documentation = (
        "Total length in calendar months of the applicant's Pennsylvania "
        "Medically Needy Only (MNO) spenddown budget period (62 P.S. § 442.1(c); "
        "42 C.F.R. § 435.831(a)(1); 55 Pa. Code §§ 181.1(b), 181.14). Defaults "
        "to 6 for the mandatory six-month spenddown period for living "
        "applicants. Shorter partial periods (1-5 months) apply ONLY when "
        "pa_medicaid_ltss_mno_shortened_budget_permitted is True (e.g., death "
        "during the budget period); retroactive and prospective months must "
        "fall within a single budget period not exceeding 6 months (values "
        "above 6 are clamped to 6). A monthly formula resets this input to 6 "
        "in unspecified months."
    )
    reference = (
        "https://www.legis.state.pa.us/WU01/LI/LI/US/HTM/1967/0/0021.004.000.042.001..HTM",
        "https://www.pacodeandbulletin.gov/secure/pacode/data/055/chapter181/s181.1.html",
        "https://www.pacodeandbulletin.gov/secure/pacode/data/055/chapter181/s181.14.html",
    )

    def formula(person, period, parameters):
        return 6
