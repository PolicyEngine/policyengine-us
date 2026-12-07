from policyengine_us.model_api import *


class medicaid_ltss_reported_gross_earned_income(Variable):
    value_type = float
    entity = Person
    label = "Reported Medicaid LTSS gross monthly earned income"
    unit = USD
    definition_period = MONTH
    default_value = -1
    documentation = (
        "Each person's actual monthly work income (SSI-defined wages under "
        "42 U.S.C. § 409(a)(4)(I), i.e., net of qualifying IRC § 125 "
        "cafeteria-plan salary reductions such as pre-tax health insurance "
        "premiums, plus net earnings from self-employment) before Medicaid LTSS "
        "income exclusions or qualified income trust deposits. A "
        "nonnegative amount, including zero, replaces the equal monthly "
        "allocation of existing annual gross SSI earned-income sources. "
        "The default -1 means unspecified and preserves that annual-source "
        "default for this person, including when other people report "
        "actual monthly amounts. Include work income outside those "
        "existing sources when reporting the actual month's amount. For "
        "Maryland MAGI-exempt applicants with seasonal, irregular, or "
        "less-than-12-month annual earnings under COMAR 10.09.24.07F(4), "
        "supply md_medicaid_ltss_annual_seasonal_or_irregular_earned_income "
        "so the screen projects one-half of expected annual earnings across "
        "the 6-month budget period instead of budgeting a lump receipt month. "
        "Each spouse reports their own income; the model combines it when "
        "couple budgeting applies."
    )
    reference = "https://regulations.delaware.gov/api/AdminCode/title16/20000/61c317a6-5b56-4745-83ff-60107295dd03#page=6"
