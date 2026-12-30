from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.az.hhs.tanf.eligibility.az_tanf_income_eligible import (
    annual_cents,
    gross_cents,
)
from policyengine_us.variables.gov.usda.snap.eligibility.student.meets_snap_non_parent_student_exception import (
    entered_by_person,
)


class az_tanf_child_only_applicant(Variable):
    value_type = bool
    entity = Person
    label = "Arizona TANF child applying through a nonapplying relative"
    documentation = (
        "Mark each child for whom a nonparent relative seeks aid only for the "
        "child. Qualifying children get the full standard regardless of rent "
        "from July 2010. Only their income sets the grant. Support received "
        "by adults on their tax returns or those adults' spouses in two-person "
        "marital units counts for them. If any qualifying child has no adult "
        "on their return, all adults' support counts. Enter support for another "
        "child at home on that child. Otherwise support on a possible payee "
        "with an unmarked minor at home disables the child-only rules. "
        "Monthly unearned income reports with no other listed income count "
        "as support unless they exceed annual support in total, in which "
        "case each month uses the annual average. If twelve reports match "
        "all annual sources and each covers an equal share of other income, "
        "the remainder is support. Otherwise mixed reports count up to "
        "average support, with residual support spread over blank months."
    )
    definition_period = MONTH
    reference = "https://www.azleg.gov/ars/46/00292.htm"

    def formula(person, period, parameters):
        return person.filled_array(False)


class az_tanf_kinship_foster_child(Variable):
    value_type = bool
    entity = Person
    label = "Arizona TANF child in a qualifying kinship foster placement"
    documentation = "Mark children in state custody placed with a nonapplying relative under A.R.S. § 46-292(R)."
    definition_period = MONTH
    reference = "https://www.azleg.gov/ars/46/00292.htm"

    def formula(person, period, parameters):
        return person.filled_array(False)


class az_tanf_qualifying_applicant(Variable):
    value_type = bool
    entity = Person
    label = "Qualifying Arizona TANF child-only applicant"
    definition_period = MONTH
    reference = "https://www.azleg.gov/ars/46/00292.htm"

    def formula_1997_08_01(person, period, parameters):
        return (
            (
                person("az_tanf_child_only_applicant", period)
                | person("az_tanf_kinship_foster_child", period)
            )
            & person("az_tanf_dependent_child", period)
            & person("az_tanf_immigration_eligible", period)
        )


class az_tanf_unallocated_care(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Arizona TANF care expenses could support more than one worker or student"
    definition_period = YEAR
    reference = "https://www.azleg.gov/ars/46/00292.htm"

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        conflict = spm_unit.filled_array(False, dtype=bool)
        # Annual care bills do not identify whose work or study required care.
        for month in period.get_subperiods(MONTH):
            children = person("az_tanf_qualifying_applicant", month)
            if not np.any(children):
                continue
            net = person("az_tanf_earned_income_after_disregard_person", month)
            marked = person("az_tanf_child_only_applicant", month) | person(
                "az_tanf_kinship_foster_child", month
            )
            other = ~marked & (
                (person("tanf_gross_earned_income", month) > 0)
                | person("is_full_time_college_student", period)
            )
            conflict |= (
                spm_unit.any(children & (net > 0))
                & spm_unit.any(other)
                & (spm_unit("az_tanf_dependent_care_deduction", month) > 0)
            )
        return conflict


def support_payees(person, period, children):
    """Adults who could receive support for a qualifying applicant."""
    adult = ~(
        person("is_child", period.this_year) | person("az_tanf_dependent_child", period)
    )
    linked = adult & person.tax_unit.any(children)
    couple = person.marital_unit.nb_persons() == 2
    # If any applicant files without an adult, the payee is unknown.
    unknown = person.spm_unit.any(children & ~person.tax_unit.any(adult))
    return adult & (linked | (couple & person.marital_unit.any(linked)) | unknown)


class az_tanf_child_only_application(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Apply Arizona TANF child-only rules"
    definition_period = MONTH
    reference = "https://www.azleg.gov/ars/46/00292.htm"

    def formula_1997_08_01(spm_unit, period, parameters):
        person = spm_unit.members
        marked = person("az_tanf_child_only_applicant", period) | person(
            "az_tanf_kinship_foster_child", period
        )
        applies = spm_unit.any(marked)
        if not np.any(applies):
            return applies
        children = person("az_tanf_qualifying_applicant", period)
        minor = person("is_child", period.this_year) | person(
            "az_tanf_dependent_child", period
        )
        support = person("child_support_received", period.this_year)
        # An adult payee does not identify which child the support belongs to.
        payees = support_payees(person, period, children)
        ambiguous = (
            spm_unit.any(children)
            & spm_unit.any(payees & (support > 0))
            & spm_unit.any(minor & ~children)
        )
        return (
            applies
            & ~ambiguous
            & ~spm_unit("az_tanf_unallocated_care", period.this_year)
        )


class az_tanf_child_only_payment_member(Variable):
    value_type = bool
    entity = Person
    label = "Child included in an Arizona TANF child-only grant"
    definition_period = MONTH
    reference = "https://www.azleg.gov/ars/46/00292.htm"

    def formula_1997_08_01(person, period, parameters):
        return person("az_tanf_qualifying_applicant", period) & person.spm_unit(
            "az_tanf_child_only_application", period
        )


def monthly_support(person, period, parameters, support, unearned):
    """Support in this month, by the adult's own monthly reports of unearned income.

    A positive report shows the support of its month. The rest of the year's support
    is spread evenly over the adult's other months. A zero there can be a blank: Core
    fills the other people with zeros when one person reports.
    """
    name = "tanf_gross_unearned_income"
    reports = person.get_holder(name).get_input_periods(person.simulation.branch_name)
    months = [m for m in period.this_year.get_subperiods(MONTH) if m in reports]
    if not months or not np.any(support > 0):
        return support

    sources = parameters(period).gov.hhs.tanf.cash.income.sources
    names = getattr(sources, "unearned", ())
    # Before the source list starts, only the upper bound is known.
    other_cents = np.zeros(person.count)
    only_support = (support > 0) & bool(names)
    for source in names:
        if source != "child_support_received":
            cents = annual_cents(person, source, period.this_year)
            other_cents += cents
            only_support &= cents == 0

    total_cents = np.zeros(person.count)
    covers_other = other_cents > 0
    known = np.zeros(person.count)
    other_months = np.full(person.count, MONTHS_IN_YEAR)
    for month in months:
        cents = annual_cents(person, name, month)
        total_cents += cents
        covers_other &= cents * MONTHS_IN_YEAR >= other_cents
        report = cents / 100
        known += where(only_support, max_(report, 0), clip(report, 0, support))
        other_months -= report > 0
    rest = np.round(max_(support * MONTHS_IN_YEAR - known, 0), 6)

    amount = max_(unearned, 0)
    amount = where(only_support, amount, min_(support, amount))
    reported_now = person(name, period) > 0 if period in months else False
    amount = where(reported_now, amount, rest / max_(other_months, 1))
    reported = other_months < MONTHS_IN_YEAR
    support_cents = np.rint(support * MONTHS_IN_YEAR * 100)
    reported &= ~(only_support & (total_cents > support_cents))
    if len(months) == MONTHS_IN_YEAR:
        # Keep twelfths of a cent until the grant is floored.
        balanced = covers_other & (total_cents == support_cents + other_cents)
        amount = where(
            balanced, unearned - other_cents / (100 * MONTHS_IN_YEAR), amount
        )
    return where(reported & (support > 0), amount, support)


class az_tanf_countable_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "Arizona TANF countable income"
    unit = USD
    definition_period = MONTH
    reference = "https://www.azleg.gov/ars/46/00292.htm"
    defined_for = StateCode.AZ

    # Keep fractional dollars until the final grant is floored.
    dtype = np.float64

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        children = person("az_tanf_child_only_payment_member", period)
        unearned = person("tanf_gross_unearned_income", period)
        floor_grant = spm_unit.any(children) | (
            spm_unit("az_tanf_immigration_excluded_members", period) > 0
        )
        if np.any(floor_grant):
            precise = gross_cents(person, period, parameters, "unearned") / (
                100 * MONTHS_IN_YEAR
            )
            unearned = where(spm_unit.project(floor_grant), precise, unearned)
        # Core fills other families with zeros when one relative reports.
        # Preserve the annual sources for families without a monthly entry.
        name = "tanf_gross_unearned_income"
        if np.any(children) and period in person.get_holder(name).get_input_periods(
            person.simulation.branch_name
        ):
            missing = ~spm_unit.any(entered_by_person(person, name, period))
            if missing.any():
                sources = parameters(period).gov.hhs.tanf.cash.income.sources
                annual = np.zeros(person.count)
                for source in getattr(sources, "unearned", ()):
                    annual += annual_cents(person, source, period.this_year)
                unearned = where(
                    spm_unit.project(missing), annual / (100 * MONTHS_IN_YEAR), unearned
                )
        earned = spm_unit("az_tanf_countable_earned_income", period)
        if not np.any(children):
            return earned + spm_unit.sum(unearned)

        support = annual_cents(person, "child_support_received", period.this_year) / (
            100 * MONTHS_IN_YEAR
        )
        # Support entered on a different child stays with that child.
        support = where(support_payees(person, period, children), support, 0)
        support = monthly_support(person, period, parameters, support, unearned)
        counted = where(
            spm_unit.any(children),
            # Support paid to the relative belongs to the applicant children.
            spm_unit.sum(where(children, unearned, support)),
            spm_unit.sum(unearned),
        )
        return earned + counted
