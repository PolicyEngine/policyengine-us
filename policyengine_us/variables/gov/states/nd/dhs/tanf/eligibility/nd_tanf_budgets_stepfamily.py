from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.de.dss.poc.de_poc_countable_income import (
    reported,
)
from policyengine_us.variables.gov.states.nd.dhs.tanf.eligibility.nd_tanf_is_outside_household import (
    is_outside_by_ids,
)
from policyengine_us.variables.gov.states.nd.dhs.tanf.eligibility.nd_tanf_is_stepparent import (
    is_stepparent_by_ids,
    paid_premiums,
    spouse_index,
)
from policyengine_us.variables.gov.states.nd.dhs.tanf.eligibility.nd_tanf_meets_deprivation_requirement import (
    entered_outside_household,
    entered_stepparent,
)
from policyengine_us.variables.gov.states.nd.dhs.tanf.income.nd_tanf_stepparent_income import (
    income_left,
)
from policyengine_us.variables.gov.states.nd.dhs.tanf.nd_tanf_work_child_care_expenses import (
    deductible_child_care,
    stepparent_pays_child_care,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    has_parent_ids,
    linked_child_count,
)


def _every_place_is_known(spm_unit, period, parameters):
    """Whether each caretaker is a parent of an eligible child, a stepparent or outside."""
    person = spm_unit.members
    year = period.this_year
    is_caretaker = person("nd_tanf_is_caretaker", period)
    qualifies = person("is_person_demographic_tanf_eligible", period)
    ssi = person("nd_tanf_receives_ssi", period)
    needy = (
        qualifies
        & ~is_caretaker
        & person("nd_tanf_meets_deprivation_requirement", period)
    )
    # A child on SSI makes a parent eligible only as the last child at home.
    eligible_child = where(person.spm_unit.any(needy & ~ssi), needy & ~ssi, needy)
    # Without ids, the caretakers on a child's return count as the parents.
    filer = person("is_tax_unit_head_or_spouse", year)
    presumed = filer & person.tax_unit.any(needy & ~has_parent_ids(person, year))
    stepparent = entered_stepparent(person, period)
    spouse = spouse_index(person, period)
    known = (
        (linked_child_count(person, year, eligible_child) > 0)
        | presumed
        | is_stepparent_by_ids(person, period, parameters)
        | is_outside_by_ids(person, period)
        | stepparent
        | ((spouse >= 0) & stepparent[spouse])
        | entered_outside_household(person, period)
    )
    return ~spm_unit.any(is_caretaker & ~known)


def _grown_child_counts(spm_unit, period):
    """Whether a grown child at home has a household of their own beside another one,
    or is a dependent whose income the model counts."""
    person = spm_unit.members
    year = period.this_year
    is_caretaker = person("nd_tanf_is_caretaker", period)
    qualifies = person("is_person_demographic_tanf_eligible", period)
    ssi = person("nd_tanf_receives_ssi", period)
    needy = (
        qualifies
        & ~is_caretaker
        & person("nd_tanf_meets_deprivation_requirement", period)
    )
    first, second = co_resident_parent_indices(person, year)
    own_household = (
        person("is_adult", year)
        & ((first >= 0) | (second >= 0))
        & (
            (linked_child_count(person, year, needy) > 0)
            | person("is_pregnant", period)
        )
    )
    theirs = ((first >= 0) & own_household[first]) | (
        (second >= 0) & own_household[second]
    )
    another = spm_unit.any(needy & ~own_household & ~theirs)
    support = max_(person("nd_tanf_child_support_received", period), 0)
    excluded = max_(person("nd_tanf_excluded_child_support", period), 0)
    income = (
        person("nd_tanf_countable_earned_income_person", period)
        + person("nd_tanf_gross_unearned_income", period)
        - min_(support, excluded)
    )
    counted = ~is_caretaker & ~qualifies & ~ssi & (income > 0)
    return spm_unit.any((own_household & ~is_caretaker) | counted) | (
        spm_unit.any(own_household) & another
    )


def _minor_caretaker_beside_adult(spm_unit, period):
    """Whether a caretaker under 18 lives with an adult caretaker."""
    person = spm_unit.members
    is_caretaker = person("nd_tanf_is_caretaker", period)
    is_adult = person("is_adult", period.this_year)
    return spm_unit.any(is_caretaker & ~is_adult) & spm_unit.any(
        is_caretaker & is_adult
    )


def _parent_on_ssi_has_support(spm_unit, period):
    """Whether support is entered for a parent or another caretaker who gets SSI."""
    person = spm_unit.members
    ssi = person("nd_tanf_receives_ssi", period)
    grown_up = person("nd_tanf_is_caretaker", period) | person(
        "is_parent", period.this_year
    )
    support = max_(person("nd_tanf_child_support_received", period), 0)
    excluded = max_(person("nd_tanf_excluded_child_support", period), 0)
    return spm_unit.any(ssi & grown_up & (support > excluded))


def _blank_beside_an_entry(spm_unit, period, parameters):
    """Whether another home's entry leaves this family without an answer it needs.

    Once one home enters nd_tanf_is_stepparent, nd_tanf_stepparent_income or nd_ccap,
    Core stores 0 for every other home. Then a stepparent's wages, or the payment of
    CCAP, would count nowhere.
    """
    person = spm_unit.members
    simulation = spm_unit.simulation
    blank = spm_unit.filled_array(False)
    if has_input_for_period(simulation, "nd_ccap", period):
        answer = spm_unit("nd_tanf_ccap_pays_for_care", period)
        blank = (
            (spm_unit("nd_tanf_work_child_care_expenses", period) > 0)
            & (answer == answer.possible_values.NOT_STATED)
            & ~reported(spm_unit, "nd_ccap", period)
        )
    role = has_input_for_period(simulation, "nd_tanf_is_stepparent", period)
    stored = "nd_tanf_stepparent_income"
    if not role and not has_input_for_period(simulation, stored, period):
        return blank
    lost = is_stepparent_by_ids(person, period, parameters)
    if not role:
        left = income_left(person, period, parameters, lost, single_stepchild=True)
        lost = lost & (left > 0) & (person(stored, period) == 0)
    # This family's own entry of the stepparent settles the month.
    entered = spm_unit.any(entered_stepparent(person, period))
    return blank | (spm_unit.any(lost) & ~entered)


def _parent_claim(spm_unit, period, parameters, stepparent, care):
    """Can the grant use the named parent's deduction without guessing a payer?"""
    person = spm_unit.members
    year = period.this_year
    first, second = co_resident_parent_indices(person, year)
    child = (
        (person("parent_1_id", year) != 0)
        & (person("parent_2_id", year) != 0)
        & ((first >= 0) != (second >= 0))
        & person("is_tax_unit_dependent", year)
        & person("is_person_demographic_tanf_eligible", period)
        & person("nd_tanf_meets_deprivation_requirement", period)
        & ~person("nd_tanf_is_caretaker", period)
    )
    parent = person("nd_tanf_is_known_parent", period)
    earns = person("tanf_gross_earned_income", period) > 0
    identified = (
        (spm_unit.nb_persons() == 3)
        & spm_unit.any(child)
        & spm_unit.any(parent & earns)
        & spm_unit.any(stepparent & earns)
        & ~spm_unit.any(person("nd_tanf_receives_ssi", period))
    )
    if not np.any(identified):
        return identified
    payment = spm_unit("nd_tanf_parent_paid_for_care", period)
    confirmed = payment == payment.possible_values.YES
    if period.start.year == 2026 and period.start.month <= 3:
        return identified & confirmed
    other = (
        (person("nd_tanf_gross_unearned_income", period) != 0)
        | (person("self_employment_income_before_lsr", year) != 0)
        | (person("sstb_self_employment_income_before_lsr", year) != 0)
        | (person("child_support_expense", year) > 0)
        | (person("alimony_expense", year) > 0)
        | (paid_premiums(person, period) > 0)
        | (child & earns)
    )
    # Use the roles from IDs. The calculated stepparent and standard of
    # need both depend on this budget decision.
    left = income_left(person, period, parameters, stepparent, single_stepchild=True)
    excess = spm_unit.sum(where(stepparent, left, 0))
    counted = person("nd_tanf_countable_earned_income_person", period)
    before_care = excess + spm_unit.sum(where(parent, counted, 0))
    p = parameters(period).gov.states.nd.dhs.tanf.benefit
    one = np.ones(spm_unit.count, dtype=int)
    standard = p.standard_of_need[one][one]
    same_grant = ~spm_unit.any(other) & (excess >= care) & (before_care < standard)
    return identified & (confirmed | same_grant)


def _payer_of_child_care_is_open(spm_unit, period, parameters):
    """Whether nothing shows who pays for child care in some month of the year.

    With two earners, keep the full budget if the payer matters and is unknown.
    The cost comes off a stepparent's income before the income test, but off a
    parent's only in the grant.
    """
    person = spm_unit.members
    is_open = spm_unit.filled_array(False)
    claimed = spm_unit.filled_array(False)
    for month in period.this_year.get_subperiods(MONTH):
        cost = spm_unit("nd_tanf_work_child_care_expenses", month)
        if not np.any(cost > 0):
            continue
        earns = person("tanf_gross_earned_income", month) > 0
        stepparent = is_stepparent_by_ids(person, month, parameters)
        if not np.any(earns & stepparent):
            continue
        outside = is_outside_by_ids(person, month)
        pays = stepparent_pays_child_care(person, month, stepparent, outside)
        # Nothing comes off if CCAP pays a part, so the payer doesn't matter then.
        care = deductible_child_care(spm_unit, month)
        unknown = (care > 0) & spm_unit.any(earns & stepparent) & ~spm_unit.any(pays)
        # An entry of the stepparent shows that the parent pays.
        unknown = unknown & ~spm_unit.any(entered_stepparent(person, month))
        if np.any(unknown):
            claim = _parent_claim(spm_unit, month, parameters, stepparent, care)
            claimed = claimed | (unknown & claim)
            unknown = unknown & ~claim
        is_open = is_open | unknown
    if np.any(claimed):
        # One month that another home's entry leaves blank keeps the full budget.
        for month in period.this_year.get_subperiods(MONTH):
            blank = _blank_beside_an_entry(spm_unit, month, parameters)
            is_open = is_open | (claimed & blank)
    return is_open


def _can_leave_people_out(spm_unit, period, parameters):
    """Whether the entries for the month let people be left out."""
    person = spm_unit.members
    child_support = person("child_support_expense", period.this_year)
    alimony = person("alimony_expense", period.this_year)
    pays_both = spm_unit.any(child_support > 0) & spm_unit.any(alimony > 0)
    return (
        (spm_unit("nd_tanf_unsettled_child_support", period) <= 0)
        & _every_place_is_known(spm_unit, period, parameters)
        & ~_grown_child_counts(spm_unit, period)
        & ~_minor_caretaker_beside_adult(spm_unit, period)
        & ~_parent_on_ssi_has_support(spm_unit, period)
        & ~pays_both
    )


def _can_leave_people_out_all_year(spm_unit, period, parameters):
    """The same for the month and for each month of the year with an eligible child.

    With one rule in some months and another one in the rest, the year's total could
    end further from the law than with either.
    """
    can = _can_leave_people_out(spm_unit, period, parameters)
    if not np.any(can):
        return can
    # The year's answer is the same in each of its months, so it is worked out once.
    # An entry for one home reads as false in all others, so entries don't count.
    stored = "nd_tanf_can_leave_people_out_all_year"
    if has_input_for_period(spm_unit.simulation, stored, period.this_year):
        return can & can_leave_people_out_each_month(spm_unit, period, parameters)
    return can & spm_unit(stored, period.this_year)


def can_leave_people_out_each_month(spm_unit, period, parameters):
    """Whether each month of the year with an eligible child lets people be left out."""
    person = spm_unit.members
    can = spm_unit.filled_array(True)
    for month in period.this_year.get_subperiods(MONTH):
        eligible_child = (
            person("is_person_demographic_tanf_eligible", month)
            & ~person("nd_tanf_is_caretaker", month)
            & person("nd_tanf_meets_deprivation_requirement", month)
        )
        can = can & (
            ~spm_unit.any(eligible_child)
            | _can_leave_people_out(spm_unit, month, parameters)
        )
    return can & ~_payer_of_child_care_is_open(spm_unit, period, parameters)


class nd_tanf_budgets_stepfamily(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Leaves people out of the North Dakota TANF household by parent ids"
    documentation = (
        "Whether a stepparent without an eligible child of their own, a caretaker "
        "outside the household and a child with two able parents at home are left "
        "out. If not, all of them stay in the grant. They stay in unless ids or entries "
        "show the place of every caretaker: a parent of an eligible child, that parent's "
        "spouse, or neither. They also stay in where the model has a gap of its own, "
        "because the two together would take the grant further from the state's "
        "amount: a grown child at home has a child or a pregnancy of their own beside "
        "another eligible child, or is a dependent with income or with a child, or "
        "the family pays both child support and alimony. The same holds if support is "
        "entered for a parent on SSI, because the model leaves it out even if it is "
        "for a child at home. Enter it for the child. They stay in too if a parent "
        "under 18 files a return beside an adult caretaker: the manual counts a minor "
        "parent as a child of their own parents' household. And they stay in if the "
        "family has a cost of child care that the state takes off, and both a "
        "stepparent and somebody else in the household have earnings, unless the "
        "payer is known or makes no difference. With one eligible child naming a "
        "resident and an absent parent and two working spouses, confirm the "
        "parent's payment in nd_tanf_parent_paid_for_care. Each cost from January "
        "through March 2026 requires confirmation unless CCAP paid a part. "
        "From April 2026, for wages alone with "
        "no other deductions, confirmation is unnecessary when the stepparent's "
        "excess covers the cost and income passes the test before care. "
        "Such a family also stays in if another family in the run enters "
        "nd_tanf_is_stepparent, nd_tanf_stepparent_income or nd_ccap and that leaves "
        "this one without an amount it needs in some month. An entry of nd_ccap does "
        "so only in a month with a cost of care and no answer in "
        "nd_tanf_ccap_pays_for_care. "
        "If the stepparent pays, enter what is left in "
        "nd_tanf_stepparent_income and no cost of child care. If the parent pays, "
        "enter nd_tanf_is_stepparent, and nd_tanf_is_left_out_child for a child of "
        "both. Before April 2026 they stay in as well if support received is entered "
        "that nd_tanf_excluded_child_support doesn't cover. Each of these reasons "
        "holds for the whole year, also if it is there in only one month: a mix of "
        "two rules could take the year's total further from the state's amount. So "
        "make an entry for every month of the year. Before April 2026 the model "
        "lacks the historical CCAP cap and deducts nothing."
    )
    definition_period = MONTH
    defined_for = StateCode.ND
    reference = (
        "https://www.nd.gov/dhs/policymanuals/40019/400_19_45_05.htm",
        "https://www.nd.gov/dhs/policymanuals/40019/400_19_105_40_55.htm",
    )

    def formula(spm_unit, period, parameters):
        child_care = add(
            spm_unit, period.this_year, ["nd_tanf_work_child_care_expenses"]
        )
        return (child_care <= 0) & _can_leave_people_out_all_year(
            spm_unit, period, parameters
        )

    def formula_2026_01_01(spm_unit, period, parameters):
        # Establish membership without applying April's uncapped deduction.
        can = _can_leave_people_out_all_year(spm_unit, period, parameters)
        bill = spm_unit("nd_tanf_work_child_care_expenses", period)
        if not np.any(bill > 0):
            return can
        cost = deductible_child_care(spm_unit, period)
        step = is_stepparent_by_ids(spm_unit.members, period, parameters)
        claim = _parent_claim(spm_unit, period, parameters, step, cost)
        blank = _blank_beside_an_entry(spm_unit, period, parameters)
        return can & ((bill <= 0) | (((cost <= 0) | claim) & ~blank))

    def formula_2026_04_01(spm_unit, period, parameters):
        return _can_leave_people_out_all_year(spm_unit, period, parameters)
