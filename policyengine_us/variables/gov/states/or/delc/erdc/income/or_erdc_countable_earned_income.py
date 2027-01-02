from policyengine_us.model_api import *
from importlib import import_module
from policyengine_us.variables.household.demographic.age.age_in_month import (
    each_age_in_month,
)
from policyengine_us.variables.gov.states.de.dss.poc.de_poc_countable_income import (
    reported,
)


PARENT_AGE_GAP = import_module(
    "policyengine_us.variables.gov.states.or.delc.erdc.or_erdc_filing_group_id"
).PARENT_AGE_GAP


def cents(amount):
    # Recover each stored amount before combining people or sources.
    return np.rint(amount.astype(float) * 100)


def annual_earnings(person, period, sources):
    """Annual cents and whether this month's pay was entered separately."""
    total = np.zeros(person.count)
    monthly = np.zeros(person.count, dtype=bool)
    for source in sources:
        amount = cents(person(source, period.this_year))
        entered = reported(person, source, period)
        if entered.any():
            amount = where(
                entered, cents(person(source, period)) * MONTHS_IN_YEAR, amount
            )
            monthly |= entered
        total += amount
    return total, monthly


class or_erdc_countable_earned_income(Variable):
    value_type = float
    entity = Person
    definition_period = MONTH
    unit = USD
    label = "Oregon ERDC countable earned income"
    defined_for = StateCode.OR
    reference = (
        "https://secure.sos.state.or.us/oard/view.action?ruleNumber=414-175-0035",
        "https://sharedsystems.dhsoha.state.or.us/DHSForms/Served/de2818.pdf#page=150",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states["or"].delc.erdc
        earned = add(person, period, p.income.countable_income.earned_sources)
        return earned * counted_workers(person, period)


def counted_workers(person, period):
    # OAR 414-175-0035(21)(a) excludes a child's earnings. A married person
    # isn't a child of the group, and the worker guide (page 150) counts the
    # income of a minor parent who applies as a caretaker. Where the entries
    # don't show who applies, the age test alone decides. A young parent's
    # earnings also count when she applies without an adult caretaker and
    # the entries show whose parent she is.
    caretaker = person("or_erdc_caretaker", period)
    unit = person.spm_unit
    child = where(
        unit("or_erdc_filing_group_unclear", period),
        person("or_erdc_under_child_age_limit", period),
        person("or_erdc_filing_group_child", period),
    )
    adult = caretaker & ~child
    entered = unit("or_erdc_family_entered", period)
    young = entered & ~unit.any(adult)
    # Without family entries, infer a minor applicant only when everyone
    # else at home is a younger dependent on the same return. Use the
    # filing group's age gap to leave possible siblings or partners alone.
    home = person.household
    age = each_age_in_month(person, period)
    dependent = child & ~caretaker & person("is_tax_unit_dependent", period.this_year)
    returns = person.tax_unit.reference_entity.members_entity_id
    alone = (
        ~entered
        & caretaker
        & (age < 18)
        & home.any(dependent)
        & (home.sum(dependent) == home.nb_persons() - 1)
        & (home.min(returns) == home.max(returns))
        & (age >= home.max(where(dependent, age, 0)) + PARENT_AGE_GAP)
    )
    return where(young, caretaker, adult) | alone
