from policyengine_us.model_api import *
from policyengine_us.tools.tin_inputs import has_taxpayer_number
from policyengine_us.variables.gov.states.de.dss.poc.de_poc_countable_income import (
    reported,
)
from policyengine_us.variables.gov.states.ne.tax.income.exemptions.ne_claimable_for_federal_child_or_dependent_credit import (
    claimable_with_taxpayer_number,
)
from policyengine_us.variables.household.demographic.person.is_qualifying_relative_dependent import (
    meets_qualifying_relative_tests,
    unclaimable_unrelated_person,
)
from policyengine_us.variables.household.demographic.tax_unit._spouse_may_be_dependent import (
    spouse_may_be_dependent,
)

# Once one return enters a value for one of these, Core stores zero or false for
# every return without an entry of its own (policyengine-core#810).
PERSON_FACTS = (
    "is_tax_unit_head_or_spouse",
    "is_irs_qualifying_child",
    "is_qualifying_child_dependent",
    "tax_filer_provides_over_half_of_support",
    "has_ssn_valid_for_work",
    "meets_ctc_child_identification_requirements",
    "meets_ctc_identification_requirements",
    "ctc_qualifying_child_ignoring_filer_identification",
    "ctc_qualifying_child",
    "ctc_child_individual_maximum",
    "ctc_adult_individual_maximum",
    "ctc_individual_maximum",
    "irs_employment_income",
    "irs_gross_income",
)
TAX_UNIT_FACTS = (
    "adjusted_gross_income",
    "taxable_income",
    "taxable_income_plus_section_911_exclusion",
    "income_tax_main_rates",
    "regular_tax_before_credits",
    "income_tax_before_surtax",
    "income_tax_before_credits",
    "ctc_tax_liability_after_preceding_credits",
    "ctc_limiting_tax_liability",
    "ctc_maximum",
    "ctc_maximum_with_arpa_addition",
    "filer_meets_ctc_identification_requirements",
    "filer_meets_child_ctc_identification_requirements",
    "ctc_phase_out_threshold",
    "ctc_refundable_maximum",
    "eitc_earned_income",
    "actc_earned_income",
    "ctc_phase_in_relevant_earnings",
    "ctc_phase_in",
    "ctc",
    "ctc_value",
    "refundable_ctc",
)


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


def credit_on_other_return(person, period):
    """Whether another return can take a federal credit for each person.

    An entry counts for the person it was made for. The others' own facts decide.
    """
    name = "ne_claimable_for_federal_child_or_dependent_credit"
    return where(
        reported(person, name, period),
        person(name, period),
        claimable_with_taxpayer_number(person, period),
    )


def ne_personal_exemption_filer_count(tax_unit, period):
    """Personal exemption credits for the filers, without the dependents."""
    person = tax_unit.members
    head, spouse, _ = roles_on_return(tax_unit, period)
    filing_status = tax_unit("filing_status", period)
    joint = filing_status == filing_status.possible_values.JOINT
    separate = filing_status == filing_status.possible_values.SEPARATE
    alone = tax_unit.nb_persons() == 1
    # Another return's entry can hide a marriage, but an inferred spouse
    # outside the head's marital unit can be an adult dependent.
    status_hidden = (
        (
            has_input_for_period(tax_unit.simulation, "filing_status", period)
            | has_input_for_period(tax_unit.simulation, "tax_unit_married", period)
        )
        & ~reported(tax_unit, "filing_status", period)
        & ~reported(tax_unit, "tax_unit_married", period)
    )
    marital_unit = person.marital_unit.reference_entity.members_entity_id
    head_marital_unit = tax_unit.project(tax_unit.max(where(head, marital_unit, -1)))
    spouse_in_couple = (marital_unit == head_marital_unit) & (
        person.marital_unit.nb_persons() == 2
    )
    married_spouse = spouse & (
        spouse_in_couple | reported(person, "is_tax_unit_spouse", period)
    )
    hidden_joint = status_hidden & tax_unit.any(married_spouse) & ~(joint | separate)
    filers = head | (spouse & tax_unit.project(joint | hidden_joint | alone))
    # Through 2017 the credits follow the filers' own federal exemptions, which
    # a filer whom another taxpayer can claim doesn't have.
    no_credit = (
        person("claimable_as_dependent_on_another_return", period)
        if period.start.year < 2018
        else credit_on_other_return(person, period)
    )
    # Once one return enters its head_spouse_count, Core reads zero for every
    # other return in the run (policyengine-core#810), so count here.
    filer_count = where(joint | hidden_joint, 2, 1)
    claimable_filers = tax_unit.sum(filers & no_credit)
    # Only a missing spouse role prevents matching claimability to the filers.
    missing_role = spouse_may_be_dependent(tax_unit, period)
    return max_(filer_count - where(missing_role, 0, claimable_filers), 0)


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
    """Whether a missing entry hides a member's or the return's own facts.

    A fact of the return that it enters itself as zero hides nothing. The values
    are read only if somebody in the run entered them, so no calculation starts.
    """
    simulation = tax_unit.simulation
    reads_zero = tax_unit.filled_array(False)
    person = tax_unit.members
    for name in PERSON_FACTS:
        if has_input_for_period(simulation, name, period):
            # Only the member who supplied a zero or false answer owns it.
            hidden = (person(name, period) == 0) & ~reported(person, name, period)
            # A blank for a filer cannot hide a dependent's own maximum or ID.
            if name in (
                "ctc_individual_maximum",
                "ctc_child_individual_maximum",
                "ctc_adult_individual_maximum",
                "meets_ctc_child_identification_requirements",
            ):
                hidden = hidden & person("is_tax_unit_dependent", period)
            reads_zero = reads_zero | tax_unit.any(hidden)
    for name in TAX_UNIT_FACTS:
        if has_input_for_period(simulation, name, period):
            no_value = tax_unit(name, period) == 0
            reads_zero = reads_zero | (no_value & ~reported(tax_unit, name, period))
    return reads_zero


def eligibility_hidden(person, period, parameters):
    """Whether somebody else's entry hides that a dependent can have the credit.

    The dependent's own entries say that they study, or that they pass the tests
    for a relative, and the value that Core stores for them says the opposite.
    """
    student = "is_full_time_student"
    relative = "is_qualifying_relative_dependent"
    # From 5 to 17 the model assumes school, and the credit doesn't depend on it.
    in_school = person("is_in_k12_school", period) & ~person("is_child", period)
    studies = (
        person("is_full_time_college_student", period)
        | person("is_in_secondary_school", period)
        | in_school
    )
    hidden = studies & ~person(student, period) & ~reported(person, student, period)
    if has_input_for_period(person.simulation, relative, period):
        hidden = hidden | (
            ~reported(person, relative, period)
            & meets_qualifying_relative_tests(person, period, parameters)
        )
    return hidden & has_taxpayer_number(person, period)


def ne_personal_exemption_count(tax_unit, period, parameters, if_hidden=None):
    """Personal exemption credits on the return, one person at a time.

    if_hidden is the count for a return whose federal credit an entry hides.
    Without it, all dependents count there.
    """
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
    eligible = person("ctc_individual_maximum", period) > 0
    dependent_with_credit = eligible & tax_unit.project(
        tax_unit("ctc_value", period) > 0
    )
    spouse_hidden = spouse_may_be_dependent(tax_unit, period)
    # These show that another return's entry can hide this one's roles, income or
    # federal credit (policyengine-core#810). Whether it takes a credit can't be
    # told then, and every dependent counts.
    entries_hidden = (
        ~tax_unit.any(head)
        | tax_unit.any(~(head | spouse | dependent))
        | (tax_unit.any(spouse) & ~(joint | separate))
        | spouse_hidden
        | return_reads_zero(tax_unit, period)
        | tax_unit.any(
            dependent & ~eligible & eligibility_hidden(person, period, parameters)
        )
    )
    dependent_counts = dependent_with_credit | tax_unit.project(entries_hidden)
    # Anybody who isn't a dependent counts, unless another return can take the
    # credit for them or they are the spouse whom a separate return lists.
    lists_other_filer = separate & (tax_unit.nb_persons() > 1)
    on_other_return = credit_on_other_return(person, period) | (
        spouse & tax_unit.project(lists_other_filer)
    )
    count = tax_unit.sum(where(dependent, dependent_counts, ~on_other_return))
    # A joint return has two filers, even if it lists only one of them. An adult
    # who reads as a dependent may be the other one.
    missing_spouse = joint & tax_unit.any(head) & ~tax_unit.any(spouse) & ~spouse_hidden
    count = count + missing_spouse
    return count if if_hidden is None else where(entries_hidden, if_hidden, count)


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
