from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person.is_qualifying_relative_dependent import (
    unclaimable_unrelated_person,
)


def count_with_filer_roles(tax_unit, period, count):
    """Keep one return's role inputs out of another's federal credit calculation."""
    if tax_unit.count == 1:
        return count(tax_unit, period)
    simulation = tax_unit.simulation
    person = tax_unit.members
    # Core defaults missing flags to false across returns (#810). A missing
    # head can leave a spouse as the only filer. A missing spouse can leave
    # the older adult as head and the wage earner as an apparent dependent.
    hidden = {}
    if has_input_for_period(simulation, "is_tax_unit_head", period):
        missing = ~tax_unit.any(person("is_tax_unit_head", period))
        if missing.any():
            hidden["is_tax_unit_head"] = missing
    if has_input_for_period(simulation, "is_tax_unit_spouse", period):
        missing = ~tax_unit.any(person("is_tax_unit_spouse", period)) & tax_unit.any(
            person("is_tax_unit_dependent", period) & ~person("is_child", period)
        )
        if missing.any():
            hidden["is_tax_unit_spouse"] = missing
    combined = has_input_for_period(simulation, "is_tax_unit_head_or_spouse", period)
    if not hidden and not combined:
        return count(tax_unit, period)

    # Recompute only the hidden roles. Federal credit and income formulas
    # need the same filers, without changing federal results outside Nebraska.
    with simulation.temporary_branch("ne_exemption_roles") as branch:
        for role, missing in hidden.items():
            branch.delete_arrays(role, period)
            branch.drop_computed_arrays()
            inferred = branch.calculate(role, period)
            branch.set_input(
                role,
                period,
                where(tax_unit.project(missing), inferred, person(role, period)),
            )
        unit = branch.populations["tax_unit"]
        if combined:
            filers = unit.members("is_tax_unit_head", period) | unit.members(
                "is_tax_unit_spouse", period
            )
            branch.set_input("is_tax_unit_head_or_spouse", period, filers)
        return count(unit, period)


def ne_personal_exemption_filer_count(tax_unit, period):
    return count_with_filer_roles(tax_unit, period, filer_count_from_roles)


def filer_count_from_roles(tax_unit, period):
    if period.start.year < 2018:
        # The filers' own exemptions on the federal return.
        return tax_unit("head_spouse_count_not_dependent_elsewhere", period)
    person = tax_unit.members
    filing_status = tax_unit("filing_status", period)
    joint = filing_status == filing_status.possible_values.JOINT
    filers = person("is_tax_unit_head", period) | (
        person("is_tax_unit_spouse", period) & tax_unit.project(joint)
    )
    credit_eligible_elsewhere = person(
        "ne_claimable_for_federal_child_or_dependent_credit", period
    )
    # Once one return enters its head_spouse_count, Core reads zero for every
    # other return in the run (policyengine-core#810), so count here.
    filer_count = where(joint, 2, 1)
    return max_(filer_count - tax_unit.sum(filers & credit_eligible_elsewhere), 0)


def takes_federal_child_or_dependent_credit(tax_unit, period, parameters):
    """Whether the return takes any federal child or dependent credit.

    Once one return enters its own credit, Core reads zero for every other
    return in the run (policyengine-core#810). Theirs then follows from what
    the phase-out leaves and from the tax or earnings that let them use it.
    """
    takes_credit = tax_unit("ctc_value", period) > 0
    if tax_unit.count == 1 or not any(
        has_input_for_period(tax_unit.simulation, credit, period)
        for credit in ("ctc", "ctc_value", "refundable_ctc")
    ):
        return takes_credit
    maximum = tax_unit("ctc_maximum_with_arpa_addition", period)
    left_after_phase_out = maximum - tax_unit("ctc_phase_out", period)
    refundable_max = tax_unit("ctc_refundable_maximum", period)
    if parameters(period).gov.irs.credits.ctc.refundable.fully_refundable:
        # Schedule 8812 (2021), lines 12 and 14a–b. Only the child credit
        # left after both reductions is refundable without earnings.
        reduction = tax_unit("ctc_arpa_phase_out", period) + tax_unit(
            "ctc_phase_out", period
        )
        refundable = max_(0, refundable_max - reduction)
    else:
        barred = tax_unit("refundable_ctc_barred_by_section_911_exclusion", period)
        refundable = where(
            barred, 0, min_(refundable_max, tax_unit("ctc_phase_in", period))
        )
    usable = tax_unit("ctc_limiting_tax_liability", period) + refundable
    return takes_credit | ((left_after_phase_out > 0) & (usable > 0))


def federal_exemption_count(tax_unit, period, parameters):
    """The number of exemptions on the federal return."""
    exemptions_count = tax_unit("exemptions_count", period)
    # Once one return enters its count or its size, Core reads zero for every
    # other return in the run (policyengine-core#810). Count their people by
    # the rules of exemptions_count then.
    person = tax_unit.members
    filer = person("is_tax_unit_head", period) | person("is_tax_unit_spouse", period)
    claimable = person("claimable_as_dependent_on_another_return", period)
    no_dependents = tax_unit(
        "head_or_spouse_is_dependent_elsewhere_without_filing_exception", period
    )
    # An unrelated member whom the filer can't claim has no exemption either.
    excluded = unclaimable_unrelated_person(person, period, parameters)
    people = tax_unit.sum(
        where(filer, ~claimable, ~excluded & ~tax_unit.project(no_dependents))
    )
    return where(exemptions_count > 0, exemptions_count, people)


def ne_personal_exemption_count(tax_unit, period, parameters):
    """Personal exemption credits on the return, one person at a time."""
    return count_with_filer_roles(
        tax_unit,
        period,
        lambda unit, year: exemption_count_from_roles(unit, year, parameters),
    )


def exemption_count_from_roles(tax_unit, period, parameters):
    if period.start.year < 2018:
        # Neb. Rev. Stat. 77-2716.01(1)(a): through tax year 2017, the number
        # of exemptions allowed on the federal return.
        return federal_exemption_count(tax_unit, period, parameters)
    person = tax_unit.members
    head = person("is_tax_unit_head", period)
    spouse = person("is_tax_unit_spouse", period)
    dependent = person("is_tax_unit_dependent", period)
    filing_status = tax_unit("filing_status", period)
    status = filing_status.possible_values
    # Schedule 8812 lists eligible dependents and reports a combined
    # credit. Use those counts only if the return takes a federal credit.
    dependent_with_credit = (
        person("ctc_individual_maximum", period) > 0
    ) & tax_unit.project(
        takes_federal_child_or_dependent_credit(tax_unit, period, parameters)
    )
    # A return without a filer, a member without a role and a spouse on a return
    # that is neither joint nor separate show that another return's entry hides
    # this one's (policyengine-core#810). The federal credit can't be told
    # then, and the dependents count.
    couple_status = (filing_status == status.JOINT) | (filing_status == status.SEPARATE)
    entries_hidden = (
        ~tax_unit.any(head | spouse)
        | tax_unit.any(~(head | spouse | dependent))
        | (tax_unit.any(spouse) & ~couple_status)
    )
    dependent_counts = dependent_with_credit | tax_unit.project(entries_hidden)
    # Anybody who isn't a dependent counts, unless another return can take the
    # credit for them or they are the spouse on a separate return.
    on_other_return = person(
        "ne_claimable_for_federal_child_or_dependent_credit", period
    ) | (spouse & tax_unit.project(filing_status == status.SEPARATE))
    count = tax_unit.sum(where(dependent, dependent_counts, ~on_other_return))
    # A joint return has two filers, even if it lists only one of them.
    missing_spouse = (
        (filing_status == status.JOINT) & tax_unit.any(head) & ~tax_unit.any(spouse)
    )
    return count + missing_spouse


class ne_exemptions(Variable):
    value_type = float
    entity = TaxUnit
    label = "Nebraska exemptions amount"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://nebraskalegislature.gov/laws/statutes.php?statute=77-2716.01",
        "https://revenue.nebraska.gov/sites/default/files/doc/tax-forms/2025/f_Individual_Income_Tax_Booklet.pdf#page=12",
        "https://revenue.nebraska.gov/sites/default/files/doc/tax-forms/2017/f_1040n_booklet.pdf#page=6",
    )
    defined_for = StateCode.NE

    def formula(tax_unit, period, parameters):
        p = parameters(period).gov.states.ne.tax.income.exemptions
        return ne_personal_exemption_count(tax_unit, period, parameters) * p.amount
