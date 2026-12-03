from policyengine_us.model_api import *


class fl_medicaid_ltss_excluded_income(Variable):
    value_type = float
    entity = Person
    label = "Florida Medicaid LTSS modeled income exclusions"
    unit = USD
    definition_period = MONTH
    documentation = (
        "Derives the Fla. Admin. Code Ann. R. 65A-1.713(2) and DCF ESS "
        "Manual §1840.1000 income exclusions represented by the screen's "
        "source facts for Florida Institutional Care Program eligibility: "
        "interest and dividends on countable resources and federally "
        "excluded resources do not count toward the income eligibility cap "
        "(they are counted only in post-eligibility patient responsibility). "
        "The exclusion is capped at unearned income remaining after valid "
        "qualified income trust deposits; valid QIT deposits must exclude "
        "already-exempt investment receipts to avoid counting the same "
        "exclusion twice. Other 65A-1.713(2) exclusions not separately "
        "classified in the monthly gross input contract (such as quarterly "
        "$30/$60 infrequent or irregular income and qualifying VA Aid and "
        "Attendance, Housebound, or Unreimbursed Medical Expense payments) "
        "are outside this derived variable and must be excluded upstream "
        "when reporting gross income."
    )
    reference = (
        "https://www.law.cornell.edu/regulations/florida/Fla-Admin-Code-Ann-R-65A-1-713",
        "https://ffic.myflfamilies.com/manual/1830.pdf#page=35",
    )

    def formula_2026_01_01(person, period, parameters):
        state = person.household("state_code", period)
        investment = max_(person("medicaid_ltss_interest_income", period), 0) + max_(
            person("medicaid_ltss_dividend_income", period), 0
        )
        remaining = max_(
            person("medicaid_ltss_qit_adjusted_unearned_income", period), 0
        )
        return where(
            state == state.possible_values.FL,
            min_(investment, remaining),
            0,
        )
