from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person.is_qualifying_relative_dependent import (
    unclaimable_unrelated_person,
)

# Once one return enters a value for one of these, Core stores zero or false for
# every return without an entry of its own (policyengine-core#810).
PERSON_FACTS = ("is_tax_unit_head_or_spouse", "ctc_individual_maximum")
TAX_UNIT_FACTS = ("adjusted_gross_income", "ctc", "ctc_value", "refundable_ctc")


def roles_on_return(tax_unit, period):
    """Who is the head, the spouse and a dependent on the return.

    Somebody alone on a return is its filer, whatever their age.
    """
    person = tax_unit.members
    alone = tax_unit.project(tax_unit.nb_persons() == 1)
    spouse = person("is_tax_unit_spouse", period)
    head = person("is_tax_unit_head", period) | (alone & ~spouse)
    dependent = person("is_tax_unit_dependent", period) & ~alone
    return head, spouse, dependent


def ne_personal_exemption_filer_count(tax_unit, period):
    """Personal exemption credits for the filers, without the dependents."""
    person = tax_unit.members
    head, spouse, _ = roles_on_return(tax_unit, period)
    filing_status = tax_unit("filing_status", period)
    joint = filing_status == filing_status.possible_values.JOINT
    alone = tax_unit.nb_persons() == 1
    filers = head | (spouse & tax_unit.project(joint | alone))
    # Through 2017 the credits follow the filers' own federal exemptions, which
    # a filer whom another taxpayer can claim doesn't have.
    no_credit = person(
        "claimable_as_dependent_on_another_return"
        if period.start.year < 2018
        else "ne_claimable_for_federal_child_or_dependent_credit",
        period,
    )
    # Once one return enters its head_spouse_count, Core reads zero for every
    # other return in the run (policyengine-core#810), so count here.
    filer_count = where(joint, 2, 1)
    return max_(filer_count - tax_unit.sum(filers & no_credit), 0)


def federal_exemption_count(tax_unit, period, parameters):
    """The number of exemptions on the federal return."""
    exemptions_count = tax_unit("exemptions_count", period)
    # Once one return enters its count or its size, Core reads zero for every
    # other return in the run (policyengine-core#810). Count their people by
    # the rules of exemptions_count then.
    person = tax_unit.members
    head, spouse, _ = roles_on_return(tax_unit, period)
    claimable = person("claimable_as_dependent_on_another_return", period)
    no_dependents = tax_unit(
        "head_or_spouse_is_dependent_elsewhere_without_filing_exception", period
    )
    # An unrelated member whom the filer can't claim has no exemption either.
    excluded = unclaimable_unrelated_person(person, period, parameters)
    people = tax_unit.sum(
        where(head | spouse, ~claimable, ~excluded & ~tax_unit.project(no_dependents))
    )
    # exemptions_count takes a minor alone on a return for a dependent, so it
    # misses that somebody else can claim this filer.
    claimable_minor_alone = (tax_unit.nb_persons() == 1) & tax_unit.any(
        person("is_tax_unit_dependent", period) & claimable
    )
    return where(
        (exemptions_count > 0) & ~claimable_minor_alone, exemptions_count, people
    )


def return_reads_zero(tax_unit, period):
    """Whether one of the facts above is stored as zero for the whole return.

    A return's own zero looks the same as one that Core stored. The values are
    read only if somebody in the run entered them, so no calculation starts.
    """
    simulation = tax_unit.simulation
    reads_zero = tax_unit.filled_array(False)
    for name in PERSON_FACTS:
        if has_input_for_period(simulation, name, period):
            has_value = tax_unit.any(tax_unit.members(name, period) != 0)
            reads_zero = reads_zero | ~has_value
    for name in TAX_UNIT_FACTS:
        if has_input_for_period(simulation, name, period):
            reads_zero = reads_zero | (tax_unit(name, period) == 0)
    return reads_zero


def ne_personal_exemption_count(tax_unit, period, parameters):
    """Personal exemption credits on the return, one person at a time."""
    if period.start.year < 2018:
        # Neb. Rev. Stat. 77-2716.01(1)(a): through tax year 2017, the number
        # of exemptions allowed on the federal return.
        return federal_exemption_count(tax_unit, period, parameters)
    person = tax_unit.members
    head, spouse, dependent = roles_on_return(tax_unit, period)
    filing_status = tax_unit("filing_status", period)
    status = filing_status.possible_values
    joint = filing_status == status.JOINT
    separate = filing_status == status.SEPARATE
    # Schedule 8812 lists eligible dependents and reports a combined
    # credit. Use those counts only if the return takes a federal credit.
    dependent_with_credit = (
        person("ctc_individual_maximum", period) > 0
    ) & tax_unit.project(tax_unit("ctc_value", period) > 0)
    # An entered spouse role can make another return's spouse look like an
    # adult dependent.
    spouse_may_be_dependent = (
        tax_unit.any(dependent & ~person("is_child", period))
        & ~tax_unit.any(spouse)
        & has_input_for_period(tax_unit.simulation, "is_tax_unit_spouse", period)
    )
    # These show that another return's entry can hide this one's roles, income or
    # federal credit (policyengine-core#810). Whether it takes a credit can't be
    # told then, and every dependent counts.
    entries_hidden = (
        ~tax_unit.any(head)
        | tax_unit.any(~(head | spouse | dependent))
        | (tax_unit.any(spouse) & ~(joint | separate))
        | spouse_may_be_dependent
        | return_reads_zero(tax_unit, period)
    )
    dependent_counts = dependent_with_credit | tax_unit.project(entries_hidden)
    # Anybody who isn't a dependent counts, unless another return can take the
    # credit for them or they are the spouse whom a separate return lists.
    lists_other_filer = separate & (tax_unit.nb_persons() > 1)
    on_other_return = person(
        "ne_claimable_for_federal_child_or_dependent_credit", period
    ) | (spouse & tax_unit.project(lists_other_filer))
    count = tax_unit.sum(where(dependent, dependent_counts, ~on_other_return))
    # A joint return has two filers, even if it lists only one of them. An adult
    # who reads as a dependent may be the other one.
    missing_spouse = (
        joint & tax_unit.any(head) & ~tax_unit.any(spouse) & ~spouse_may_be_dependent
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
