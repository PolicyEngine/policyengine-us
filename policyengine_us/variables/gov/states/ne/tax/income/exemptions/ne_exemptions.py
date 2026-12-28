from policyengine_us.model_api import *


def ne_personal_exemption_filer_count(tax_unit, period):
    if period.start.year < 2018:
        # The filers' own exemptions on the federal return.
        return tax_unit("head_spouse_count_not_dependent_elsewhere", period)
    person = tax_unit.members
    filers = person("is_tax_unit_head", period) | (
        person("is_tax_unit_spouse", period)
        & person.tax_unit("tax_unit_is_joint", period)
    )
    credit_eligible_elsewhere = person(
        "ne_claimable_for_federal_child_or_dependent_credit", period
    )
    # Once one return enters its head_spouse_count, Core reads zero for every
    # other return in the run (policyengine-core#810), so count here.
    filer_count = where(tax_unit("tax_unit_is_joint", period), 2, 1)
    return max_(filer_count - tax_unit.sum(filers & credit_eligible_elsewhere), 0)


def takes_federal_child_or_dependent_credit(tax_unit, period):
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
    usable = tax_unit("ctc_limiting_tax_liability", period) + min_(
        tax_unit("ctc_refundable_maximum", period), tax_unit("ctc_phase_in", period)
    )
    return takes_credit | ((left_after_phase_out > 0) & (usable > 0))


def federal_exemption_count(tax_unit, period):
    """The number of exemptions on the federal return."""
    exemptions_count = tax_unit("exemptions_count", period)
    # Once one return enters its count or its size, Core reads zero for every
    # other return in the run (policyengine-core#810). Count their people by
    # the rules of exemptions_count then.
    person = tax_unit.members
    filer = person("is_tax_unit_head_or_spouse", period)
    claimable = person("claimable_as_dependent_on_another_return", period)
    no_dependents = tax_unit(
        "head_or_spouse_is_dependent_elsewhere_without_filing_exception", period
    )
    people = tax_unit.sum(where(filer, ~claimable, ~tax_unit.project(no_dependents)))
    return where(exemptions_count > 0, exemptions_count, people)


def ne_personal_exemption_count(tax_unit, period):
    """Personal exemption credits on the return, one person at a time."""
    if period.start.year < 2018:
        # Neb. Rev. Stat. 77-2716.01(1)(a): through tax year 2017, the number
        # of exemptions allowed on the federal return.
        return federal_exemption_count(tax_unit, period)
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
    ) & tax_unit.project(takes_federal_child_or_dependent_credit(tax_unit, period))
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
    return where(
        tax_unit.any(head),
        max_(count, ne_personal_exemption_filer_count(tax_unit, period)),
        count,
    )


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
        return ne_personal_exemption_count(tax_unit, period) * p.amount
