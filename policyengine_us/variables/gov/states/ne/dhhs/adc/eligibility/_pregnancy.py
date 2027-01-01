from policyengine_us.model_api import *
from policyengine_us.tools.parameters import FIRST_MODELED_YEAR

# A younger child entered alone is presumed to have an omitted caregiver.
MIN_AGE_LIVING_ALONE = 16


def dependent_child(members, period, parameters):
    p = parameters(period).gov
    # 468 NAC 2-007 covers the entire birthday month. In January use
    # January's age because the prior month belongs to another year.
    before = period.last_month if period.start.month > 1 else period
    age = members("age_in_month", before)
    is_student = members("is_in_secondary_school", period)
    age_limits = p.hhs.tanf.cash.eligibility.age_limit
    under_limit = age < where(is_student, age_limits.student, age_limits.non_student)
    # 468 NAC 2-006.01 requires a relative, conservator or guardian at home.
    alone = (members.household.nb_persons() == 1) & (
        members("age_in_month", period) >= MIN_AGE_LIVING_ALONE
    )
    return under_limit & ~alone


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


def outside_unborn_unit(person, period, parameters):
    """People outside a grant unit whose only dependent child is unborn."""
    from policyengine_us.variables.gov.states.ne.dhhs.adc.eligibility.ne_adc_unit_member import (
        monthly_qualification,
    )

    member = person("ne_adc_unit_member", period)
    qualified = monthly_qualification(person, period, parameters, grant=True)
    pregnant = member & qualified & qualifying_pregnancy(person, period, parameters)
    child = member & dependent_child(person, period, parameters)
    only_unborn = person.spm_unit.any(pregnant) & ~person.spm_unit.any(child)
    # 468 NAC 2-007.01 includes the pregnant person and spouse.
    return only_unborn & ~person.marital_unit.any(pregnant)
