from policyengine_core.periods import instant

from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.wa.dshs.tanf.income.wa_tanf_student_earnings_exempt import (
    _is_unit_caretaker,
    _may_have_own_child_in_unit,
)


def get_wa_on_ssi(person, period):
    """Whether somebody gets SSI in the month (WAC 388-408-0020(1)(d)).

    The model works out SSI for everybody who could get it. That alone doesn't
    show that the person applied, so an amount counts only when ssi or
    takes_up_ssi_if_eligible is entered.
    """
    simulation = person.simulation
    entered = has_input_for_period(simulation, "ssi", period) or has_input_for_period(
        simulation, "takes_up_ssi_if_eligible", period.this_year
    )
    amount = person("ssi", period) > 0
    return person("receives_ssi", period) | (amount & entered)


def _is_older_dependent_on_ssi(person, period, parameters):
    """Whether a dependent on SSI is too old for a child here and no caretaker.

    Children in these programs are under 21 (WAC 388-404-0005(3)).
    """
    # The model has this age from July 2010 on. In an earlier month everybody's
    # income counts.
    if period.start < instant("2010-07-01"):
        return np.zeros(person.count, dtype=bool)
    year = period.this_year
    p = parameters(period).gov.states.wa.dshs.sfa.student_pathway
    older_dependent = person("is_tax_unit_dependent", year) & (
        person("age", year) >= p.age_eligible.thresholds[-1]
    )
    return (
        get_wa_on_ssi(person, period)
        & older_dependent
        & ~_is_unit_caretaker(person, period)
    )


def get_wa_parent_on_ssi_is_open(spm_unit, period, parameters):
    """Whether a dependent on SSI with income could be a parent in this family.

    By what is entered, an older dependent on SSI can be the parent of a child in
    the unit or an older sibling. The income of a parent counts and that of a
    sibling doesn't (WAC 388-408-0020(2)(b)). Until parent ids or
    own_children_in_household tell the two apart, the grant is for everybody in
    the family, and everybody's income counts.
    """
    person = spm_unit.members
    dependent = _is_older_dependent_on_ssi(person, period, parameters)
    if not np.any(dependent):
        return spm_unit.any(dependent)
    has_income = (person("tanf_gross_earned_income", period) > 0) | (
        person("tanf_gross_unearned_income", period) > 0
    )
    return spm_unit.any(
        dependent & has_income & _may_have_own_child_in_unit(person, period)
    )


def get_wa_ssi_applies(person, period, parameters):
    """Whether somebody is on SSI and the family doesn't keep its earlier grant.

    Then the person's immigration status and savings don't count. With a business
    loss next to a child on SSI or a working student, everybody counts.
    """
    # This file imports the other one.
    from policyengine_us.variables.gov.states.wa.dshs.tanf.eligibility.wa_tanf_income_eligible import (
        get_wa_loss_keeps_grant,
    )

    return get_wa_on_ssi(person, period) & ~get_wa_loss_keeps_grant(
        person.spm_unit, period, parameters
    )


def get_wa_left_out_for_ssi(person, period, parameters):
    """Whether SSI keeps somebody out of the unit (WAC 388-408-0020(1)(d))."""
    return get_wa_ssi_applies(person, period, parameters) & ~(
        get_wa_parent_on_ssi_is_open(person.spm_unit, period, parameters)
    )


def get_wa_ssi_income_left_out(person, period, parameters):
    """Whether the income of somebody on SSI doesn't count for the family.

    WAC 388-408-0020(2)(b) counts the income of a parent, stepparent, spouse or
    caretaker relative on SSI, and that of a child. So this leaves out the income
    of an older dependent who cares for nobody. The model doesn't know how other
    adults are related to the child, so their income counts. So does the income
    of an older dependent who, by what is entered, could be the parent of a child
    in the unit.
    """
    dependent = _is_older_dependent_on_ssi(person, period, parameters)
    if not np.any(dependent):
        return dependent
    return (
        dependent
        & ~_may_have_own_child_in_unit(person, period)
        & get_wa_left_out_for_ssi(person, period, parameters)
    )


def get_wa_payment_standard(size, period, parameters):
    """The payment standard for a number of people, and $0 for nobody."""
    p = parameters(period).gov.states.wa.dshs.tanf
    size_capped = clip(size, 1, p.maximum_family_size)
    return where(size > 0, p.payment_standard.amount[size_capped], 0)


def get_wa_ssi_income_deduction(spm_unit, period, parameters):
    """The most that the adults' income is reduced by for members on SSI.

    They stay out of the unit, but WAC 388-408-0020(2)(a) counts them in the
    household size for income deductions. WAC 388-450-0130(3) takes off the
    difference between the payment standard with and without them. For TANF and
    SFA, get_wa_ssi_deduction_from_adults keeps it within the adults' income.
    """
    # The payment standards start on this day: the model carries its first values
    # back to 2015. An earlier month has only an entered standard, so there is no
    # difference to take off.
    if period.start < instant("2015-01-01"):
        return 0
    family = spm_unit("spm_unit_size", period.this_year)
    unit = spm_unit("wa_tanf_assistance_unit_size", period)
    return get_wa_payment_standard(
        family, period, parameters
    ) - get_wa_payment_standard(unit, period, parameters)


class wa_tanf_assistance_unit_size(Variable):
    value_type = int
    entity = SPMUnit
    label = "Washington TANF and SFA assistance unit size"
    documentation = (
        "The number of people in the family who don't get SSI. Enter receives_ssi "
        "or ssi for somebody on SSI. An amount that the model works out counts only "
        "once takes_up_ssi_if_eligible is entered. Everybody counts while a "
        "dependent of 21 or older on SSI, who has other income, could be the parent "
        "of a child in the family. Parent ids or own_children_in_household show "
        "whether that is so. Everybody also counts if a business loss lowers "
        "somebody's earnings and a child or another dependent gets SSI, or a student "
        "of 19 or 20 in secondary school has wages."
    )
    definition_period = MONTH
    defined_for = StateCode.WA
    reference = "https://app.leg.wa.gov/wac/default.aspx?cite=388-408-0020"

    def formula(spm_unit, period, parameters):
        left_out = get_wa_left_out_for_ssi(spm_unit.members, period, parameters)
        return max_(
            spm_unit("spm_unit_size", period.this_year) - spm_unit.sum(left_out), 0
        )
