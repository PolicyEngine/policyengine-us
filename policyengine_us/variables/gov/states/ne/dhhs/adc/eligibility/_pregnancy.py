from policyengine_us.model_api import *
from policyengine_us.tools.own_entries import entered_values, reported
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
    name = "current_pregnancy_month"
    term = 9
    available = (
        (period.start.year - FIRST_MODELED_YEAR) * MONTHS_IN_YEAR
        + period.start.month
        - 1
    )
    records = entered_values(members, name, period) is not None
    previous = month = np.zeros(members.count, dtype=int)
    seen = np.zeros(members.count, dtype=bool)
    # Include a tenth observation so a run of ones expires after month nine.
    for offset in range(min(available, term), -1, -1):
        when = period.offset(-offset, "month")
        entry = members(name, when)
        if records:
            # Another household's entry can turn a blank into an array zero.
            own = reported(members, name, when)
            entry = where(own, entry, previous)
            seen |= own
        repeated = (entry > 0) & (entry == previous)
        month = where(repeated, month + 1, min_(entry, term))
        previous = entry
    first = parameters(period).gov.states.ne.dhhs.adc.eligibility.first_pregnancy_month
    # Preserve the early 2015 inference from a first dated entry. For
    # example, eight in July establishes six in May unless a zero was given.
    if records and period.start < (2015, 7, 1):
        for ahead in range(1, term - first + 1):
            when = period.offset(ahead, "month")
            own = reported(members, name, when)
            month = where(~seen & own, members(name, when) - ahead, month)
            seen |= own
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
