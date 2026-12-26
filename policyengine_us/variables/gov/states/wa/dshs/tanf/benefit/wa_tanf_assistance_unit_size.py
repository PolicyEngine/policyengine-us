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


def get_wa_ssi_income_left_out(person, period, parameters):
    """Whether the income of somebody on SSI doesn't count for the family.

    WAC 388-408-0020(2)(b) counts the income of a parent, stepparent, spouse or
    caretaker relative on SSI, and that of a child. Children in these programs
    are under 21 (WAC 388-404-0005(3)). So this leaves out the income of an older
    dependent who cares for nobody. The model doesn't know how other adults are
    related to the child, so their income counts. So does the income of an older
    dependent who, by what is entered, could be the parent of a child in the unit.
    """
    year = period.this_year
    p = parameters(period).gov.states.wa.dshs.sfa.student_pathway
    older_dependent = person("is_tax_unit_dependent", year) & (
        person("age", year) >= p.age_eligible.thresholds[-1]
    )
    return (
        get_wa_on_ssi(person, period)
        & older_dependent
        & ~_is_unit_caretaker(person, period)
        & ~_may_have_own_child_in_unit(person, period)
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
        "once takes_up_ssi_if_eligible is entered."
    )
    definition_period = MONTH
    defined_for = StateCode.WA
    reference = "https://app.leg.wa.gov/wac/default.aspx?cite=388-408-0020"

    def formula(spm_unit, period, parameters):
        on_ssi = get_wa_on_ssi(spm_unit.members, period)
        return max_(
            spm_unit("spm_unit_size", period.this_year) - spm_unit.sum(on_ssi), 0
        )
