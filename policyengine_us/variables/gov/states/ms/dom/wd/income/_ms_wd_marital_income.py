"""The couple's income for Mississippi Working Disabled, less what an ineligible spouse's income is excluded for."""

from policyengine_us.model_api import *


def ms_wd_marital_income(person, period):
    """Return the marital unit's gross unearned and earned income.

    Working Disabled uses liberalized budgeting (Chapter 400, 400.10.05).
    Two amounts come off an ineligible spouse's income before it counts:

    - The manual's exclusion table excludes, under liberalized and SSI
      budgeting alike, "Income used by an ineligible spouse or parent used
      to make court-ordered support payments" (page 48). The spouse's child
      support is legally mandated. Alimony counts as court-ordered
      unless the payer reports that it rests only on an agreement.
    - For "a WD eligible with an ineligible spouse", "allocations to
      ineligible children rules apply" (400.06, page 33). Each ineligible
      child's allocation comes off the ineligible spouse's income
      (400.12.02, Step 1, page 52). For an adult applicant, the SSI
      allocation amount applies only to children of the worker or
      the spouse (400.11, pages 48 and 49).

    Both come off that spouse's unearned income first and the rest off
    earned income (page 52; POMS SI 01320.145 C.3 for the support).

    "If a couple wants WD coverage, both must be disabled and both must be
    working a minimum of 40 hours per month" (400.06, page 31). A spouse who
    does not meet both tests is the ineligible spouse.
    NOTE: The model has no application input, so two spouses who each meet
    both tests are budgeted as a Working Disabled couple.
    """
    unearned = person("ms_wd_gross_unearned_income", period)
    earned = person("ms_wd_gross_earned_income", period)
    has_spouse = person.marital_unit.nb_persons() > 1
    can_join_couple = person("ms_wd_disability_eligible", period) & person(
        "ms_wd_work_eligible", period
    )
    ineligible_spouse = has_spouse & ~can_join_couple
    child_support = person("child_support_expense", period, options=[DIVIDE])
    alimony = where(
        person("alimony_is_court_ordered", period.this_year),
        person("alimony_expense", period, options=[DIVIDE]),
        0,
    )
    support = max_(child_support + alimony, 0)
    allocation = person.marital_unit.sum(
        where(
            can_join_couple,
            person("ms_wd_ineligible_child_allocations", period),
            0,
        )
    )
    excluded = (support + allocation) * ineligible_spouse
    from_unearned = min_(excluded, max_(unearned, 0))
    from_earned = min_(excluded - from_unearned, max_(earned, 0))
    return (
        person.marital_unit.sum(unearned - from_unearned),
        person.marital_unit.sum(earned - from_earned),
    )
