"""The couple's income for Mississippi Working Disabled, less support a nonapplying spouse pays."""

from policyengine_us.model_api import *


def ms_wd_marital_income(person, period):
    """Return the marital unit's gross unearned and earned income.

    Working Disabled uses liberalized budgeting (Chapter 400, 400.10.05), and
    the manual's exclusion table excludes, under liberalized and SSI
    budgeting alike, "Income used by an ineligible spouse or parent used to
    make court-ordered support payments" (page 47). A nonapplying spouse is an
    ineligible spouse (400.10.03, page 41). As in SSI's deeming (POMS SI
    01320.145 C.3), the support comes off that spouse's unearned income first
    and the rest off earned income.

    The spouse's child support and alimony expenses are treated as such
    payments.
    NOTE: The model has no application input, so a spouse who does not meet
    the disability test is taken as the nonapplying spouse; a disabled spouse
    is budgeted as part of an eligible couple.
    """
    unearned = person("ms_wd_gross_unearned_income", period)
    earned = person("ms_wd_gross_earned_income", period)
    has_spouse = person.marital_unit.nb_persons() > 1
    nonapplying_spouse = has_spouse & ~person("ms_wd_disability_eligible", period)
    support = (
        max_(add(person, period, ["child_support_expense", "alimony_expense"]), 0)
        * nonapplying_spouse
    )
    from_unearned = min_(support, max_(unearned, 0))
    from_earned = min_(support - from_unearned, max_(earned, 0))
    return (
        person.marital_unit.sum(unearned - from_unearned),
        person.marital_unit.sum(earned - from_earned),
    )
