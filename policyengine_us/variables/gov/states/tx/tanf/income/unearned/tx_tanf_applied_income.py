from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi.eligibility.resources.deemed._ssi_spouses import (
    _ssi_spouse_index,
)
from policyengine_us.variables.gov.states.tx.tanf.assistance_unit.tx_tanf_immigration_disqualified_parent import (
    has_unknown_parent,
    lives_with_named_parent,
)
from policyengine_us.variables.gov.states.tx.tanf.income.earned.tx_tanf_gross_earned_income import (
    counted_income,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    household_member_indices,
)


def supported_members(person, period, members):
    """How many of `members` each person can claim or has to support, each once.

    These are the `members` on the person's return and, on another return in the home:
    - the person's children, as parent ids show,
    - everyone on the return of the person's spouse,
    - children whose ids name no parent in the home, on a return that claims a child of
      the person or that the other parent of such a child files. Nothing entered rules
      out that these are the person's children too.
    """
    year = period.this_year
    person_index = np.arange(person.count)
    tax_unit = person.tax_unit.reference_entity.members_entity_id
    dependent = person("is_tax_unit_dependent", period)
    unplaced = (
        dependent
        & has_unknown_parent(person, period)
        & ~lives_with_named_parent(person, year)
    )
    spouse = _ssi_spouse_index(person, year)
    first, second = co_resident_parent_indices(person, year)

    # Pairs of a parent and such a return, as one number for each pair.
    tax_units = np.max(tax_unit, initial=0) + 1
    both = (first >= 0) & (second >= 0)
    shared_returns = np.concatenate(
        (
            first[first >= 0] * tax_units + tax_unit[first >= 0],
            second[second >= 0] * tax_units + tax_unit[second >= 0],
            first[both] * tax_units + tax_unit[second[both]],
            second[both] * tax_units + tax_unit[first[both]],
        )
    )

    count = person.tax_unit.sum(members)
    for member in household_member_indices(person):
        on_other_return = (member >= 0) & (tax_unit[member] != tax_unit)
        own_child = dependent[member] & (
            (first[member] == person_index) | (second[member] == person_index)
        )
        with_spouse = (spouse >= 0) & (tax_unit[member] == tax_unit[spouse])
        may_be_own_child = unplaced[member] & np.isin(
            person_index * tax_units + tax_unit[member], shared_returns
        )
        count = count + (
            members[member]
            & on_other_return
            & (own_child | with_spouse | may_be_own_child)
        )
    return count


class tx_tanf_applied_income(Variable):
    value_type = float
    entity = Person
    label = "Texas TANF applied income of a parent disqualified by immigration status"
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
        p = parameters(period).gov.states.tx.tanf
        earned = counted_income(person, period, p.income.sources.earned)
        net_earned = max_(earned - p.income.deductions.work_expense, 0)
        # A-1326.2: ongoing child support is the children's own income.
        sources = [
            s for s in p.income.sources.unearned if s != "child_support_received"
        ]
        unearned = counted_income(person, period, sources)
        payments = counted_income(
            person, period, ["child_support_expense", "alimony_expense"]
        )

        # § 372.409(b)(4): the budgetary needs of the parent and of each member
        # the parent supports who is outside the certified group "for any reason
        # other than failing to meet" the citizenship rules, such as a child on SSI.
        # It makes no difference which parent claims the child.
        in_group = add(
            person, period, ["tx_tanf_eligible_child", "tx_tanf_eligible_parent"]
        )
        eligible_status = person("is_citizen_or_legal_immigrant", period.this_year)
        supported = eligible_status & (in_group == 0)
        size = 1 + supported_members(person, period, supported)
        # A-1424.1: a spouse, or a child aged 19 or older, counts as an adult.
        is_adult = person("is_tax_unit_head_or_spouse", period) | (
            person("age_in_month", period) >= p.age_threshold.student_dependent
        )
        has_second_adult = supported_members(person, period, supported & is_adult) > 0
        needs = p.needs_standard.budgetary_needs
        needs_amount = where(
            has_second_adult,
            needs.caretaker_with_second_parent.calc(size),
            needs.caretaker_without_second_parent.calc(size),
        )
        return max_(net_earned + unearned - payments - needs_amount, 0)
