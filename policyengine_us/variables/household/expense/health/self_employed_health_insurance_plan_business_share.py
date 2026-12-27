from policyengine_us.model_api import *


class self_employed_health_insurance_plan_business_share(Variable):
    value_type = float
    entity = Person
    label = (
        "Share of income from the business with the self-employed health insurance plan"
    )
    unit = "/1"
    definition_period = YEAR
    default_value = 1
    documentation = (
        "For a person with several businesses of the same kind, the share of "
        "that kind's income that comes from the one business under which the "
        "health insurance plan is established. The self-employed health "
        "insurance deduction is limited to that business's earned income (one "
        "Form 7206 for each business with a plan), and the income inputs hold "
        "only totals for each kind. Divide the business's own net profit (Form "
        "7206 line 4) by the person's total net profit from Schedule C "
        "businesses, from farms or from partnerships, whichever kind it is. For "
        "an S corporation, divide its wages (line 11) by "
        "s_corp_shareholder_medicare_wages, whether the corporation made a "
        "profit or a loss. For example, for a plan under a business that made "
        "$1,000 beside another that made $50,000, enter 1,000 / 51,000 = "
        "0.0196078. The default of 1 means that "
        "the plan's business earns all of the kind's income. Name the kind in "
        "self_employed_health_insurance_plan_business; without a name, the "
        "share applies to whichever kind then has the largest earned income. "
        "For Schedule C businesses, farms and partnerships, enter 0 when the "
        "plan's business had a loss, and 1 when it had a profit but the "
        "person's other businesses of the kind had a net loss: that loss still "
        "lowers the limit, because the totals net it. When the kind's total is "
        "zero or a loss, the limit is 0 at any share. A share entered for one "
        "year carries over to later years, even when the named kind changes; "
        "enter 1 for the year when the plan's business becomes the only one of "
        "its kind. The model reads a share below 0 as 0 and above 1 as 1. The "
        "share does not say whether the business is a specified service trade "
        "or business, so the qualified business income deduction still splits a "
        "Schedule C plan's deduction between those businesses and the others by "
        "net profit."
    )
    reference = (
        "https://uscode.house.gov/us/usc/t26/s162/#l-2-A",
        "https://www.irs.gov/pub/irs-prior/f7206--2025.pdf#page=1",
        # More than one health plan and business.
        "https://www.irs.gov/pub/irs-prior/i7206--2025.pdf#page=2",
    )
