from policyengine_us.model_api import *


class md_medicaid_ltss_excluded_bank_interest(Variable):
    value_type = float
    entity = Person
    label = "Maryland excludable accrued bank-account interest"
    unit = USD
    definition_period = MONTH
    default_value = 0
    documentation = (
        "Monthly interest accrued on qualifying bank/financial-institution "
        "accounts excluded from countable income under SPA MD-09-03 and "
        "COMAR 10.09.24.07G(1), .07I, and .07J(26) (distinct from countable "
        "bond or investment interest). Disregarded in Maryland's medically "
        "needy / COMAR 10.09.24.10D(6) available-income test (NOT deducted "
        "before the federal 300% SSI SPECIAL_INCOME gross income cap). A "
        "monthly formula resets this input to 0 in unspecified months."
    )
    reference = "https://regs.maryland.gov/us/md/exec/comar/10.09.24.07"

    def formula(person, period, parameters):
        return 0
