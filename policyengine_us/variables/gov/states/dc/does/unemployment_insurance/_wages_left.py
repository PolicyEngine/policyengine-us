from policyengine_us.variables.gov.states._ui_claim_wages import claim_wages
from policyengine_us.variables.gov.states._ui_wages_left import infer_wages_left

# D.C. Code § 51-107(c)(2) takes out pay received from the end of the earlier base
# period to the start of the earlier benefit year. That base period is the first four of
# the last five completed quarters, so this can reach the fifth quarter and the part of
# the next one before the year began, and no others.
MOST_QUARTERS_REDUCED = 2


def most_high_quarter_wages(p):
    """The highest quarter's wages that give the maximum weekly benefit amount."""
    return p.wba.max_amount * p.wba.divisor


def wages_left(person, period, parameters):
    """The total, the highest quarter and the number of quarters left (infer_wages_left)."""
    p = parameters(period).gov.states.dc.does.unemployment_insurance
    most_high_quarter = most_high_quarter_wages(p)
    return infer_wages_left(
        claim_wages(person),
        period,
        "dc_ui_base_period_wages",
        "dc_ui_high_quarter_wages",
        "dc_ui_quarters_with_wages",
        gives_the_most=lambda high_quarter: high_quarter >= most_high_quarter,
        most_quarters_reduced=MOST_QUARTERS_REDUCED,
    )
