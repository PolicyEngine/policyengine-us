from policyengine_us.model_api import *


def before_first_application(person, period, parameters):
    """Flag the months before the year's first application for Medicaid.

    The model decides Medicaid enrollment for a whole year, and Colorado's Adult
    Financial grants are monthly. Someone who first applies in June doesn't receive
    Medicaid in January. Reported current coverage, or a renewal before the
    application, shows that the person had Medicaid already. Coverage for the month
    before an application comes later and isn't counted here.
    """
    p = parameters(period).gov.hhs.medicaid.eligibility.work_requirements
    if not p.applies:
        return np.zeros(person.count, dtype=bool)
    year = period.this_year
    first_application = np.zeros(person.count, dtype=int)
    had_coverage = person("receives_medicaid", year)
    for month in year.get_subperiods(MONTH):
        review = person("medicaid_community_engagement_review", month)
        kinds = review.possible_values
        waiting = first_application == 0
        had_coverage = had_coverage | (waiting & (review == kinds.RENEWAL))
        first_application = where(
            waiting & (review == kinds.APPLICATION),
            month.start.month,
            first_application,
        )
    return (first_application > period.start.month) & ~had_coverage


def receives_medicaid_this_month(person, period, parameters):
    """Use evidenced coverage before a renewal without dating its termination."""
    year = period.this_year
    enrolled = person("co_adult_financial_medicaid_enrolled", year)
    renewal = person("co_adult_financial_medicaid_renewal_month", year)
    # The Colorado review input records initiation, not a termination date.
    # Keep the annual determination from the review month onward.
    prior_coverage = period.start.month < renewal
    return prior_coverage | (
        enrolled & ~before_first_application(person, period, parameters)
    )
