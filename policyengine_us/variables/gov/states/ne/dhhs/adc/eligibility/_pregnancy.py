from policyengine_us.model_api import *
from policyengine_us.tools.parameters import FIRST_MODELED_YEAR


def dependent_child(members, period, parameters):
    p = parameters(period).gov
    age = members("age_in_month", period)
    is_student = members("is_in_secondary_school", period)
    age_limits = p.hhs.tanf.cash.eligibility.age_limit
    return age < where(is_student, age_limits.student, age_limits.non_student)


def qualifying_pregnancy(members, period, parameters):
    # 468 NAC 1-002.46 and 2-007.10(1). Like WIC, advance a carried
    # entry only while the same month appears without a break.
    entry = members("current_pregnancy_month", period)
    term = 9
    month = min_(entry, term)
    available = (
        (period.start.year - FIRST_MODELED_YEAR) * MONTHS_IN_YEAR
        + period.start.month
        - 1
    )
    repeated = entry > 0
    for offset in range(1, min(available, term - 1) + 1):
        previous = members("current_pregnancy_month", period.offset(-offset, "month"))
        repeated = repeated & (previous == entry)
        month = month + repeated
    # Eight increments take a carried 1 to month nine. Reject a run
    # already in progress before that window so it cannot stay at nine.
    if available >= term:
        earlier = members("current_pregnancy_month", period.offset(-term, "month"))
        month = where(repeated & (earlier == entry), 0, month)
    first = parameters(period).gov.states.ne.dhhs.adc.eligibility.first_pregnancy_month
    return members("is_pregnant", period.this_year) & (month >= first) & (month <= term)
