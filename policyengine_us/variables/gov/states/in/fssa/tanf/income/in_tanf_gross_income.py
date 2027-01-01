from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.tanf.cash.income._clear_case import (
    PARENT_AGE_GAP,
)
from policyengine_us.variables.gov.hhs.tanf.cash.income._farm_and_partnership_profit import (
    farm_and_partnership_profit,
)
from policyengine_us.variables.gov.states.de.dss.poc.de_poc_countable_income import (
    reported,
)
from policyengine_us.variables.gov.states.hi.dhs.tanf._entries import (
    full_time_student,
    has_entry,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    linked_child_count,
)


def is_clear_member(person, year):
    """Count income for the head and the spouse in a clear case.

    Everyone else keeps the earlier result, such as a pupil, whose earnings
    are disregarded, and the whole household when a grown child could have
    been classified as the spouse.
    """
    age = person("age", year)
    head = person("is_tax_unit_head", year)
    spouse = person("is_tax_unit_spouse", year)
    home = person.spm_unit
    head_age = home.max(where(head, age, 0))
    possible_child = spouse & (age <= head_age - PARENT_AGE_GAP)
    return (head | spouse) & ~home.any(possible_child)


def counted_profit(person, period, parameters):
    """The month's profit, unless entered totals of earnings already hold it.

    A month's own total does. So do the totals of other months if they match
    the year's profit, as FSSA 3410.10 leaves seasonal profit in its season,
    and the person has no wages or self-employment income for the year.
    """
    year = period.this_year
    name = "tanf_gross_earned_income"
    profit = farm_and_partnership_profit(person, year)
    if not np.any(profit > 0):
        return profit
    total = np.zeros(person.count)
    for month in year.get_subperiods(MONTH):
        if has_input_for_period(person.simulation, name, month):
            total += where(reported(person, name, month), person(name, month), 0)
    # Whole dollars can miss the year's profit by a dollar a month. Totals beyond
    # that hold other pay, such as wages, and don't show a season.
    season = (total > 0) & (np.abs(total - profit) <= MONTHS_IN_YEAR)
    # Beside yearly wages a match can be chance: half a year of equal wages and
    # profit adds up to the year's profit. The list of sources starts in July 2010.
    date = "2010-07-01" if period.start < (2010, 7, 1) else period
    sources = parameters(date).gov.hhs.tanf.cash.income.sources.earned
    season &= ~np.any([person(source, year) != 0 for source in sources], axis=0)
    held = reported(person, name, period) | season
    return where(is_clear_member(person, year) & ~held, profit, 0) / MONTHS_IN_YEAR


def is_full_time_pupil(person, period, parameters):
    """Whether a person is a dependent child of the case who studies full time.

    Without an entry the model takes everybody of 5 to 17 as a full-time
    pupil. Somebody who files, has a child or is the oldest in the home can
    be the caretaker of the case, so main's result stays there.
    """
    year = period.this_year
    # The federal age limits start in July 2010. Earlier months use them too.
    date = "2010-07-01" if period.start < (2010, 7, 1) else period
    limits = parameters(date).gov.hhs.tanf.cash.eligibility.age_limit
    age = person("age", year)
    secondary = person("is_in_secondary_school", year)
    child = age < where(secondary, limits.student, limits.non_student)
    caretaker = (
        person("is_tax_unit_head_or_spouse", year)
        | person("is_parent", year)
        | (person("own_children_in_household", year) > 0)
        | (linked_child_count(person, year) > 0)
        | (age == person.spm_unit.max(age))
    )
    # One family's school entry sets the others' blank answers to false.
    own = has_entry(person, "is_full_time_student", period)
    full_time = full_time_student(person, period) | (secondary & ~own)
    return child & ~caretaker & full_time


def counted_earnings(person, period, parameters):
    """Monthly earnings, farm and partnership profit included."""
    profit = counted_profit(person, period, parameters)
    earned = person("tanf_gross_earned_income", period) + profit
    # 470 IAC 10.3-4-4(a)(9), filed on October 31, 2007.
    if period.start < (2007, 12, 1):
        return earned
    return where(is_full_time_pupil(person, period, parameters), 0, earned)


class in_tanf_gross_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "Indiana TANF gross income"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://iga.in.gov/laws/2025/ic/titles/12/#12-14-1-1.7",
        "https://www.law.cornell.edu/regulations/indiana/470-IAC-10.3-4-4",
        "https://www.in.gov/fssa/dfr/files/2800.pdf#page=10",
        # PDF pages 6, 11
        "https://www.in.gov/fssa/dfr/files/2800.pdf#page=6",
    )
    defined_for = StateCode.IN

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        participating = person("in_tanf_is_participating_member", period)
        earned = counted_earnings(person, period, parameters)
        return spm_unit.sum(where(participating, earned, 0)) + spm_unit(
            "in_tanf_unearned_income", period
        )
