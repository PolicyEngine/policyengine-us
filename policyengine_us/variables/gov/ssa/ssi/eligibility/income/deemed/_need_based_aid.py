"""People whose income SSI doesn't deem because they receive need-based aid."""

from policyengine_us.variables.gov.ssa.ssi.eligibility.status._receives_public_income_maintenance import (
    reported_aid,
)


def receives_need_based_aid(person, period):
    """Whether SSI leaves out all of this person's income when it deems.

    20 CFR 416.1161(a)(2) leaves out a public income-maintenance payment
    that an ineligible spouse or parent receives, "and any income which was
    counted or excluded in figuring the amount of that payment". POMS SI
    01320.141 C.1 assumes that the agency considered all of the person's
    income.

    NOTE: 20 CFR 416.1123(e)(2) counts the part of a veterans benefit that
    is paid for a dependent as the dependent's own income. No entry holds
    that part, so nothing changes for a parent or spouse with a VA payment,
    though a VA pension based on need is on the list, too.
    """
    year = period.this_year
    has_va_payment = person("receives_veterans_pension", year) | (
        person("veterans_benefits", year) > 0
    )
    return reported_aid(person, period) & ~has_va_payment
