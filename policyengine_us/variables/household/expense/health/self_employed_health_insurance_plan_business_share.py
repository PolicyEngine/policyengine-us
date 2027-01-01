from policyengine_us.model_api import *


class self_employed_health_insurance_plan_business_share(Variable):
    value_type = float
    dtype = np.float64
    entity = Person
    definition_period = YEAR
    unit = "/1"
    default_value = 1
    label = (
        "Share of income from the business with the self-employed health insurance plan"
    )
    documentation = (
        "For a person with several businesses of the same kind, the share of "
        "that kind's income that comes from the one business under which the "
        "health insurance plan is established. The self-employed health "
        "insurance deduction is limited to that business's earned income, and "
        "the income inputs hold only totals for each kind. Divide the business's "
        "own net profit (Form 7206 line 4) by the person's total net profit "
        "from Schedule C businesses, from farms or from partnerships, whichever "
        "kind it is. For an S corporation, divide its wages (line 11) by "
        "s_corp_shareholder_medicare_wages. For example, for a plan under a "
        "business that made $1,000 beside another that made $50,000, enter "
        "1,000 / 51,000 = 0.0196078. The default of 1 means that the plan's "
        "business earns all of the kind's income. Name the kind in "
        "self_employed_health_insurance_plan_business. Without a name, the "
        "share applies to whichever kind then has the largest earned income. "
        "For Schedule C businesses, farms and partnerships, enter 0 when the "
        "plan's business had a loss. A share entered for one year carries over "
        "to later years, so enter 1 for the year when the plan's business "
        "becomes the only one of its kind. A share below 0 counts as 0 and "
        "one above 1 as 1."
    )
    reference = (
        "https://www.law.cornell.edu/uscode/text/26/162#l_2_A",
        "https://www.irs.gov/pub/irs-prior/f7206--2025.pdf#page=1",
        "https://www.irs.gov/instructions/i7206",
    )
