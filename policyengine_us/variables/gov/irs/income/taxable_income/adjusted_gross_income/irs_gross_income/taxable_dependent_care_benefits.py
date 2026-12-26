from policyengine_us.model_api import *
from policyengine_us.variables.household.income.person.dependent_care_employer_benefits import (
    form_2441_line_15,
    form_2441_part_iii_line_15,
)
from policyengine_us.variables.household.expense.retirement._ira_supplied_contributions import (
    _is_supplied,
)


def dependent_line_1e(person, period, parameters):
    """A tax unit dependent's own Form 1040 line 1e, in whole cents.

    This is the dependent's taxable_dependent_care_benefits: the amount the
    caller supplied, their reported Form 2441 line 26, or their own line 15.
    That variable's formula also figures the filer's exclusion, which needs
    the filing status. The filing status in turn depends on the measures that
    read the amount here.

    One group differs. Someone in the home who can't care for themselves can
    be the dependent's own qualifying person: IRC 21(b)(1)(B) disregards IRC
    152(b)(1), and 21(b)(1)(C) covers a spouse. Benefits for their care can
    be excluded, and the model does not figure that exclusion. Until line 26
    is reported, the amount here is zero for such a household.
    """
    name = "taxable_dependent_care_benefits"
    if name not in parameters(period).gov.irs.gross_income.sources:
        return person.filled_array(0.0)
    amount = None
    if _is_supplied(person.simulation, name, period):
        amount = person.simulation.get_array(name, period)
    if amount is None:
        incapable = person("is_incapable_of_self_care", period)
        may_exclude = person.household.sum(incapable) > incapable.astype(int)
        computed = where(may_exclude, 0, form_2441_line_15(person, period))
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
