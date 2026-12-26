from policyengine_us.model_api import *


class self_employed_health_insurance_plan_business_profit(Variable):
    value_type = float
    entity = Person
    label = "Net profit of the business with the self-employed health insurance plan"
    unit = USD
    definition_period = YEAR
    default_value = -1
    uprating = "calibration.gov.irs.soi.self_employment_income"
    documentation = (
        "Net profit of the one business under which the person's health "
        "insurance plan is established (Form 7206 line 4): Schedule C line 31, "
        "Schedule F line 34, or the partnership's Schedule K-1 box 14 code A "
        "earnings. Enter it when the person has more than one business of that "
        "kind, and name the kind in "
        "self_employed_health_insurance_plan_business. The income inputs hold "
        "one or two totals for each kind, so without this amount the "
        "self-employed health insurance deduction is limited to the earned "
        "income from every business of the kind. This is not additional "
        "income: include it in the kind's income input too. An amount above "
        "the kind's total means that the person's other businesses of the kind "
        "had a net loss. Enter zero if the plan's business had a loss. A "
        "negative value means the amount was not supplied. The model does not "
        "use this amount when the plan business is UNSPECIFIED or "
        "S_CORPORATION. For a plan under one of several S corporations, enter "
        "only that corporation's wages in s_corp_shareholder_medicare_wages. "
        "This amount does not say whether the business is a specified service "
        "trade or business, so the qualified business income deduction still "
        "shares a Schedule C plan's deduction between those businesses and the "
        "others by their net profit."
    )
    reference = (
        "https://uscode.house.gov/us/usc/t26/s162/#l-2-A",
        "https://www.irs.gov/pub/irs-prior/f7206--2025.pdf#page=1",
        # More than one health plan and business.
        "https://www.irs.gov/pub/irs-prior/i7206--2025.pdf#page=2",
    )
