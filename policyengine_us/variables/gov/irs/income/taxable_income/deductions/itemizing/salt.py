from policyengine_us.model_api import *
from policyengine_us.tools.parameters import FIRST_MODELED_YEAR
from policyengine_us.variables.gov.states.de.dss.poc.de_poc_countable_income import (
    reported,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    PARENT_AGE_GAP,
)


class meets_dependent_income_or_age_test_for_itemized_payments(Variable):
    value_type = bool
    entity = Person
    definition_period = YEAR
    label = "Meets a dependent income or age test for itemized payments"
    reference = "https://uscode.house.gov/us/usc/t26/s152/"

    def formula(person, period, parameters):
        # At or above the exemption amount, only a qualifying child
        # can be claimed. Disability removes the child's age limit.
        p = parameters(period).gov.irs
        limits = p.dependent.ineligible_age
        student = person("is_full_time_student", period)
        age = person("age", period)
        income = person("irs_gross_income", period).astype(np.float64)
        limit = np.rint(100 * p.income.exemption.amount)
        return (
            (np.rint(100 * income) < limit)
            | (age < where(student, limits.student, limits.non_student))
            | person("is_permanently_and_totally_disabled", period)
        )


def payment_dependents(tax_unit, period):
    person = tax_unit.members
    name = "is_tax_unit_dependent"
    dependent = person(name, period)
    simulation = tax_unit.simulation
    if tax_unit.count < 2 or not has_input_for_period(simulation, name, period):
        return dependent
    if period.start.year < FIRST_MODELED_YEAR:
        return dependent

    # A later set_input array answers for everyone. The holder records
    # these writes by branch and period, separately from the original records.
    # A write in any branch keeps the entered answers.
    writes = getattr(simulation.get_holder(name), "_ltss_set_inputs", ())
    if any(written == period for _, written in writes):
        return dependent

    # Core fills omitted answers with false when anyone supplies an input, and
    # only the original records tell an omission from an explicit false. Keep
    # the entered dependents for a return with a dependent answer of its own,
    # and for one without the head or spouse answers that another return has:
    # the filled false would make its filers dependents.
    entered = reported(person, name, period)
    keeps = tax_unit.any(entered)
    for flag in ("is_tax_unit_head", "is_tax_unit_spouse"):
        if has_input_for_period(simulation, flag, period):
            keeps = keeps | ~tax_unit.any(reported(person, flag, period))
    # The head and spouse formulas stop for every return if one return names
    # roles for only some members or doesn't name exactly one head.
    role = person("tax_unit_role_input", period)
    roles = role.possible_values
    named = tax_unit.sum(role != roles.UNSPECIFIED)
    complete = (
        (named == tax_unit.nb_persons())
        & (tax_unit.sum(role == roles.HEAD) == 1)
        & (tax_unit.sum(role == roles.SPOUSE) <= 1)
    )
    if not entered.any() or keeps.all() or np.any((named > 0) & ~complete):
        return dependent
    head = person("is_tax_unit_head", period)
    spouse = person("is_tax_unit_spouse", period)
    filer = head | spouse
    # A married child and spouse can out-earn the parent supporting them.
    # Even a strict income lead is inconclusive if someone outside the
    # inferred couple is at least as old as the head and has earnings, or if
    # the entered filing status isn't one of a married couple.
    income = person("irs_gross_income", period).astype(np.float64)
    filer_cents = np.rint(100 * tax_unit.sum(where(filer, income, 0)))
    other_cents = np.rint(100 * tax_unit.max(where(filer, 0, income)))
    age = person("age", period)
    head_age = tax_unit.project(tax_unit.max(where(head, age, 0)))
    earned_cents = np.rint(100 * person("earned_income", period).astype(np.float64))
    status = tax_unit("filing_status", period)
    statuses = status.possible_values
    status_entered = reported(tax_unit, "filing_status", period)
    not_a_couple = (
        status_entered
        & tax_unit.any(spouse)
        & (status != statuses.JOINT)
        & (status != statuses.SEPARATE)
    )
    older_filer = tax_unit.any(
        ~filer
        & (age >= head_age)
        & ((earned_cents >= 1) | tax_unit.project(not_a_couple))
    )
    claimable = person(
        "meets_dependent_income_or_age_test_for_itemized_payments", period
    )
    # An older member may file and claim both inferred filers unless
    # they filed a joint return.
    open_return = (
        tax_unit.any(~filer & (age >= head_age) & ~claimable)
        & tax_unit.all(~filer | claimable)
        & ~(status_entered & (status == statuses.JOINT))
    )
    # A false spouse answer for the head alone leaves the partner unknown.
    flag = "is_tax_unit_spouse"
    if has_input_for_period(simulation, flag, period):
        partner = (
            ~filer
            & ~claimable
            & (np.abs(head_age - age) < PARENT_AGE_GAP)
            & ~reported(person, flag, period)
        )
        open_return |= (
            tax_unit.any(partner)
            & ~tax_unit.any(spouse | person("is_separated", period))
            & ~status_entered
        )
    use_roles = complete | ((filer_cents > other_cents) & ~older_filer & ~open_return)
    return where(tax_unit.project(~keeps & use_roles), ~filer, dependent)


def payments_count_on_return(tax_unit, period):
    # Count only nondependents' payments unless the return may be missing
    # a filer: no identified filer, a missing joint filer, or a spouse
    # treated as a dependent in a two-person marriage on this return.
    person = tax_unit.members
    dependent = payment_dependents(tax_unit, period)
    filers = tax_unit.sum(~dependent)
    status = tax_unit("filing_status", period)
    joint = status == status.possible_values.JOINT
    marriage = person.marital_unit
    unit_id = tax_unit.members_entity_id
    missing_spouse = (
        dependent
        & (marriage.nb_persons() == 2)
        & marriage.any(~dependent)
        & (marriage.min(unit_id) == marriage.max(unit_id))
    )
    unresolved = (filers == 0) | (joint & (filers <= 1)) | tax_unit.any(missing_spouse)
    return ~dependent | tax_unit.project(unresolved)


def filer_real_estate_taxes(tax_unit, period):
    eligible = payments_count_on_return(tax_unit, period)
    return tax_unit.sum(
        where(eligible, tax_unit.members("real_estate_taxes", period), 0)
    )


class salt(Variable):
    value_type = float
    entity = TaxUnit
    definition_period = YEAR
    label = "State and local taxes subject to the SALT deduction"
    unit = USD
    reference = "https://www.ecfr.gov/current/title-26/section-1.164-1"

    def formula(tax_unit, period, parameters):
        sources = parameters(
            period
        ).gov.irs.deductions.itemized.salt_and_real_estate.sources
        total = tax_unit.empty_array()
        for source in sources:
            if source == "real_estate_taxes":
                total += filer_real_estate_taxes(tax_unit, period)
            else:
                total += add(tax_unit, period, [source])
        return total
