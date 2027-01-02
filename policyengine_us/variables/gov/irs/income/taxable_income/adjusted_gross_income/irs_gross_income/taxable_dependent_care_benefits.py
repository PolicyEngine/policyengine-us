from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    linked_child_count,
)
from policyengine_us.variables.household.income.person.dependent_care_employer_benefits import (
    form_2441_line_15,
    form_2441_part_iii_line_15,
)
from policyengine_us.variables.household.expense.retirement._ira_supplied_contributions import (
    supplied_amount,
)


def may_have_own_qualifying_person(person, period, parameters):
    """Whether someone in the home could be a dependent's own qualifying person.

    IRC 152(b)(1) treats a dependent as having no dependents, so a dependent
    can exclude benefits only for the care of:
    - someone who can't care for themselves, because IRC 21(b)(1)(B)
      disregards IRC 152(b)(1), and 21(b)(1)(C) covers a spouse;
    - their own child under 13, if the child gets over half of their support
      from parents who are divorced, separated or living apart (IRC 21(e)(5);
      Treas. Reg. 1.21-1(b)(5)).
    No input holds whose care the benefits pay for, or how much of a child's
    support comes from the parents. A child isn't the person's own here if the
    ids name two other parents, or if a parent they name lives in the home: the
    parents then don't live apart. One id that names somebody elsewhere leaves
    the other parent open, so the child can still be the person's own.
    """
    p = parameters(period).gov.irs.credits.cdcc.eligibility
    child = person("age", period) < p.child_age
    parent_1 = person("parent_1_id", period)
    parent_2 = person("parent_2_id", period)
    has_two_ids = (parent_1 != 0) & (parent_2 != 0) & (parent_1 != parent_2)
    first, second = co_resident_parent_indices(person, period)
    has_parent_at_home = (first >= 0) | (second >= 0)
    possible = person("is_incapable_of_self_care", period) | (
        child & ~has_two_ids & ~has_parent_at_home
    )
    others = person.household.sum(possible) > possible.astype(int)
    return others | (linked_child_count(person, period, child) > 0)


def care_benefits_are_open(person, period, parameters):
    """Whether a tax unit dependent received care benefits that may be excluded.

    If someone in the home could be the dependent's own qualifying person, the
    benefits may be excluded, and the model does not figure that exclusion. The
    question stays open until line 26 of Form 2441 is reported or the taxable
    amount is supplied. Until then the dependent's IRA deduction, taxable
    Social Security and 2020 unemployment compensation exclusion leave line 1e
    out, and add the income in 32 bits. Added in whole cents without the
    benefits, it could fall just below a limit that the income with the
    benefits is above.
    """
    waits = (
        person("is_tax_unit_dependent", period)
        & (form_2441_line_15(person, period) > 0)
        & (person("taxable_dependent_care_benefits_reported", period) < 0)
    )
    if (
        not waits.any()
        or supplied_amount(person, "taxable_dependent_care_benefits", period)
        is not None
    ):
        return person.filled_array(False)
    return waits & may_have_own_qualifying_person(person, period, parameters)


def dependent_line_1e(person, period, parameters):
    """A tax unit dependent's own Form 1040 line 1e, in whole cents.

    This is the dependent's taxable_dependent_care_benefits: the amount the
    caller supplied, their reported Form 2441 line 26, or their own line 15.
    That variable's formula also figures the filer's exclusion, which needs
    the filing status. The filing status in turn depends on the measures that
    read the amount here.

    One group differs. The amount here is zero for a dependent whose
    care_benefits_are_open, even if their IRA deduction could take out all
    their compensation. Their adjusted gross income would then be the same
    either way, but the deduction itself wouldn't, and Oklahoma's sales tax
    credit reads it.
    """
    name = "taxable_dependent_care_benefits"
    if name not in parameters(period).gov.irs.gross_income.sources:
        return person.filled_array(0.0)
    amount = supplied_amount(person, name, period)
    if amount is None:
        computed = where(
            care_benefits_are_open(person, period, parameters),
            0,
            form_2441_line_15(person, period),
        )
        reported = person("taxable_dependent_care_benefits_reported", period)
        amount = where(reported >= 0, reported, computed)
    return np.round(np.float64(max_(amount, 0)), 2)


class taxable_dependent_care_benefits(Variable):
    value_type = float
    entity = Person
    label = "Taxable dependent care benefits"
    documentation = (
        "Employer dependent care benefits above the IRC 129 exclusion (Form "
        "2441 line 26, reported on Form 1040 line 1e from 2022). Box 1 wages "
        "leave out all of dependent_care_employer_benefits, so this adds "
        "back the part received (line 15) that cannot be excluded. Members "
        "who are not tax unit dependents split the return's amount by their "
        "own line 15. A tax unit dependent's amount is for their own return: "
        "the model holds no qualifying person for it, so it is all of their "
        "line 15. A supplied taxable_dependent_care_benefits_reported of "
        "zero or more replaces the person's computed amount. Supply that "
        "rather than this variable, because an input here replaces the "
        "formula for every person in the simulation that year."
    )
    unit = USD
    definition_period = YEAR
    reference = (
        # IRC 129(a)(1) (the exclusion) and 129(a)(2)(B) (the excess is
        # gross income).
        "https://www.law.cornell.edu/uscode/text/26/129#a",
        # Form 2441 Part III, line 26: taxable benefits, to Form 1040 line 1e.
        "https://www.irs.gov/pub/irs-prior/f2441--2025.pdf#page=2",
        # Purpose of form: benefits "you (or your spouse if filing jointly)"
        # received.
        "https://www.irs.gov/pub/irs-prior/i2441--2025.pdf#page=1",
        # IRC 152(b)(1): a dependent is "treated as having no dependents".
        "https://www.law.cornell.edu/uscode/text/26/152#b_1",
    )

    def formula(person, period, parameters):
        tax_unit = person.tax_unit
        # Each person's part of Form 2441 line 15: line 12 benefits less
        # amounts forfeited or carried forward (line 14).
        line_15 = form_2441_line_15(person, period)
        # This return's Part III leaves out tax unit dependents, as
        # irs_gross_income does.
        filer_line_15 = form_2441_part_iii_line_15(person, period)
        # The tax_unit projector returns each member's unit-level value.
        unit_line_15 = tax_unit.sum(filer_line_15)
        exclusion = tax_unit("dependent_care_assistance_exclusion", period)
        # Line 26: line 15 less the line 25 exclusion. Line 22 (benefits from
        # the filer's own business) is zero for employee benefits.
        unit_taxable = max_(unit_line_15 - exclusion, 0)
        share = np.divide(
            filer_line_15,
            unit_line_15,
            out=np.zeros_like(line_15),
            where=unit_line_15 > 0,
        )
        # A tax unit dependent's own Form 2441: the model holds no qualifying
        # person for that return (IRC 152(b)(1) bars the ordinary qualifying
        # child), so lines 16 and 25 are zero and line 26 is their own line 15.
        dependent = person("is_tax_unit_dependent", period)
        computed = where(dependent, line_15, unit_taxable * share)
        # A supplied line 26 amount of zero or more replaces this person's
        # computed amount; a negative amount, such as the default -1, means
        # not supplied.
        reported = person("taxable_dependent_care_benefits_reported", period)
        return where(reported >= 0, reported, computed)
