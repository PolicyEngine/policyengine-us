"""State income disregards for medically needy aged, blind or disabled applicants."""

from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi.eligibility.resources.deemed._ssi_spouses import (
    _ssi_couple_total,
)


def medically_needy_disregards(
    person,
    period,
    parameters,
    earned,
    unearned,
    *,
    joint=None,
    spouse_earned=0,
    spouse_unearned=0,
):
    """Return earnings, unearned income and the remaining SSI general exclusion.

    The monthly SSI budget pools two applicants' incomes before exclusions.
    The annual spouse adjustment compares one applicant's income alone and
    with income allocated from a spouse outside the applicant group.
    """
    state = person.household("state_code_str", period.this_year)
    gov = parameters(period).gov
    groups = gov.hhs.medicaid.eligibility.categories
    p = groups.medically_needy.limit.income
    general = gov.ssa.ssi.income.exclusions.general
    applies = np.isin(state, p.individual_disregard_states)
    if not applies.any():
        return earned + spouse_earned, unearned + spouse_unearned, general

    # MN Stat. 256B.056 subd. 1b includes the disregard in the standard,
    # so its individual amount is zero. CT UPM 5030.15 A applies the
    # disregard to each member's unearned income only. UPM 5045.10 D
    # adds amounts deemed from other people without another disregard.
    amount = groups.senior_or_disabled.income.disregard.individual[state]
    if period.unit == YEAR:
        amount = amount * MONTHS_IN_YEAR
    amount = where(applies, amount, 0)
    own_earned, own_unearned = earned, unearned
    if joint is not None and joint.any():
        own_earned = where(joint, person("ssi_earned_income", period), earned)
        own_unearned = where(
            joint,
            person("medicaid_senior_or_disabled_unearned_income", period),
            unearned,
        )

    # Illinois PM 15-04-03-a. Only qualifying income earns an exemption.
    # For one applicant, another household member's income in the standard
    # can use that same exemption. SSI is already outside the source list.
    illinois = state == "IL"
    if illinois.any():
        contributions = add(person, period, p.il.contribution_sources)
        if joint is None:
            # In a one-applicant budget, the spouse's contributions
            # cannot make the spouse's income eligible for the exemption.
            other = (
                _ssi_couple_total(person, period.this_year, contributions)
                - contributions
            )
            own_earned = own_earned + spouse_earned
            own_unearned = own_unearned + where(
                illinois, max_(spouse_unearned - other, 0), 0
            )
        own_unearned = own_unearned - where(illinois, max_(contributions, 0), 0)

    unearned_exempt = min_(amount, max_(own_unearned, 0))
    earned_exempt = where(
        illinois, min_(amount - unearned_exempt, max_(own_earned, 0)), 0
    )
    if joint is not None and joint.any():
        # Pool the exemptions only after each has been capped separately.
        unearned_exempt = where(
            joint,
            _ssi_couple_total(person, period.this_year, unearned_exempt),
            unearned_exempt,
        )
        earned_exempt = where(
            joint,
            _ssi_couple_total(person, period.this_year, earned_exempt),
            earned_exempt,
        )
    return (
        earned + spouse_earned - earned_exempt,
        unearned
        + spouse_unearned
        - min_(unearned_exempt, max_(unearned + spouse_unearned, 0)),
        where(applies, 0, general),
    )
