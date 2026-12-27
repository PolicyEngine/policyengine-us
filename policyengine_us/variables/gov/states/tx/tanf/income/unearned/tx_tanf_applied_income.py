from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi.eligibility.resources.deemed._ssi_spouses import (
    _ssi_spouse_index,
)
from policyengine_us.variables.gov.states._spouses import state_is_married
from policyengine_us.variables.gov.states.tx.tanf.assistance_unit.tx_tanf_immigration_disqualified_parent import (
    has_unknown_parent,
)
from policyengine_us.variables.gov.states.tx.tanf.income.earned.tx_tanf_gross_earned_income import (
    counted_income,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    household_member_indices,
)


def income_before_needs(person, period, parameters):
    """Income after the work expense and the support paid to people outside the home."""
    p = parameters(period).gov.states.tx.tanf.income
    earned = counted_income(person, period, p.sources.earned)
    # A-1326.2: ongoing child support is the children's own income.
    sources = [s for s in p.sources.unearned if s != "child_support_received"]
    return (
        max_(earned - p.deductions.work_expense, 0)
        + counted_income(person, period, sources)
        - counted_income(person, period, ["child_support_expense", "alimony_expense"])
    )


def unmarried_minor(person, period, parameters):
    """Someone whom the parents have to support, also with an own return."""
    minor_age = parameters(period).gov.states.tx.tanf.age_threshold.minor_child
    return (person("age_in_month", period) < minor_age) & ~state_is_married(
        person, period.this_year
    )


def supported_members(person, period, parameters, members):
    """How many of `members` each person can claim or has to support, each once.

    The first count has the `members` on the person's return and, on another return in
    the home, the person's children, as parent ids show, and everyone on the return of
    the person's spouse. The second count has the others who may be the person's
    children: an id is missing, and the age or a disability allows that both parents
    can claim them (26 U.S.C. 152(c)).
    """
    year = period.this_year
    person_index = np.arange(person.count)
    tax_unit = person.tax_unit.reference_entity.members_entity_id
    age = person("age", year)
    dependent = person("is_tax_unit_dependent", period)
    minor = unmarried_minor(person, period, parameters)
    on_ssi = person("receives_ssi", period) | (person("ssi", period) > 0)
    # Someone whom both parents can claim or have to support, whoever does.
    of_both = minor | person("is_irs_qualifying_child", year) | (dependent & on_ssi)
    may_be_child = has_unknown_parent(person, period) & of_both
    spouse = _ssi_spouse_index(person, year)
    first, second = co_resident_parent_indices(person, year)

    def is_child(row):
        return (row >= 0) & (
            (first[row] == person_index) | (second[row] == person_index)
        )

    shown = person.tax_unit.sum(members)
    unsettled = np.zeros(person.count)
    for member in household_member_indices(person):
        elsewhere = (member >= 0) & members[member] & (tax_unit[member] != tax_unit)
        with_spouse = (spouse >= 0) & (tax_unit[member] == tax_unit[spouse])
        own_child = of_both[member] & is_child(member)
        grandchild = is_child(first[member]) | is_child(second[member])
        shown = shown + (elsewhere & (own_child | with_spouse))
        unsettled = unsettled + (
            elsewhere
            & ~(own_child | with_spouse | grandchild)
            & may_be_child[member]
            & (age[member] < age)
        )
    return shown, unsettled


def remaining_income(person, period, parameters):
    """The income of a disqualified parent that is left after the budgetary needs.

    § 372.409(b)(4): the needs of the parent and of each member the parent supports who
    is outside the certified group "for any reason other than failing to meet" the
    citizenship rules, such as a child on SSI. It makes no difference which parent
    claims the child. The second amount also takes off the needs of those who may be
    the parent's children.
    """
    p = parameters(period).gov.states.tx.tanf
    in_group = add(
        person, period, ["tx_tanf_eligible_child", "tx_tanf_eligible_parent"]
    )
    eligible_status = person("is_citizen_or_legal_immigrant", period.this_year)
    supported = eligible_status & (in_group == 0)
    # A-1424.1: a spouse, or a child aged 19 or older, counts as an adult.
    is_adult = (
        person("is_tax_unit_head_or_spouse", period)
        & ~unmarried_minor(person, period, parameters)
    ) | (person("age_in_month", period) >= p.age_threshold.student_dependent)
    income = income_before_needs(person, period, parameters)
    members = supported_members(person, period, parameters, supported)
    adults = supported_members(person, period, parameters, supported & is_adult)

    def after_needs(member_count, adult_count):
        needs = p.needs_standard.budgetary_needs
        size = 1 + member_count
        needs_amount = where(
            adult_count > 0,
            needs.caretaker_with_second_parent.calc(size),
            needs.caretaker_without_second_parent.calc(size),
        )
        return max_(income - needs_amount, 0)

    return after_needs(members[0], adults[0]), after_needs(sum(members), sum(adults))


class tx_tanf_applied_income(Variable):
    value_type = float
    entity = Person
    label = "Texas TANF applied income of a parent disqualified by immigration status"
    documentation = (
        "Zero in a home with tx_tanf_has_unsettled_income, where the parent's income "
        "counts with the ordinary deductions instead."
    )
    unit = USD
    definition_period = MONTH
    reference = (
        # Subsection (b) for a parent, (d) for a stepparent and (e) for the parent of an
        # unmarried minor parent, which take off the same amounts, in force since
        # September 1, 2009.
        "https://www.law.cornell.edu/regulations/texas/1-Tex-Admin-Code-SS-372-409",
        # A-1362.1.
        "https://fhb.hhs.texas.gov/handbooks/texas-works-handbook/a-1360-determining-countable-income-special-household-situations",
        "https://fhb.hhs.texas.gov/sites/default/files/documents/laws-regulations/forms/H1100/H1100.pdf#page=1",
    )
    defined_for = "tx_tanf_immigration_disqualified_parent"

    def __init__(self, baseline_variable=None):
        super().__init__(baseline_variable)
        # Keep fractions of a cent through the income limit and the grant.
        self.dtype = np.float64

    def formula(person, period, parameters):
        unsettled = person.spm_unit("tx_tanf_has_unsettled_income", period)
        return where(unsettled, 0, remaining_income(person, period, parameters)[0])
