from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi.eligibility.income.ssi_earned_income import (
    ssi_earned_income_before_nese_deduction,
)


class medicaid_ltss_gross_earned_income(Variable):
    value_type = float
    entity = Person
    label = "Medicaid LTSS gross monthly earned income"
    unit = USD
    definition_period = MONTH
    documentation = (
        "Each person's own monthly work income before Medicaid LTSS income "
        "exclusions or qualified income trust deposits. Defaults to one "
        "twelfth of the annual SSI earnings base before the federal "
        "self-employment deduction or spousal deeming. A nonnegative "
        "medicaid_ltss_reported_gross_earned_income supplies the actual "
        "month's amount for that person, including work income outside "
        "those sources. Unspecified people retain the annual-source "
        "default independently of other people's monthly reports. Each "
        "spouse reports their own income; the model combines it when "
        "couple budgeting applies."
    )
    reference = "https://regulations.delaware.gov/api/AdminCode/title16/20000/61c317a6-5b56-4745-83ff-60107295dd03#page=6"

    def formula(person, period, parameters):
        reported = person("medicaid_ltss_reported_gross_earned_income", period)
        use_annual = reported == -1
        if not use_annual.any():
            return max_(reported, 0)
        annual_earnings = ssi_earned_income_before_nese_deduction(
            person, period.this_year, parameters
        )
        annual_default = max_(annual_earnings / MONTHS_IN_YEAR, 0)
        return where(use_annual, annual_default, max_(reported, 0))
