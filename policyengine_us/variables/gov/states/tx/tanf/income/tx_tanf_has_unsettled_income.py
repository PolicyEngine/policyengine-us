from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi.eligibility.resources.deemed._ssi_spouses import (
    _ssi_spouse_index,
)
from policyengine_us.variables.gov.states.tx.tanf.assistance_unit.tx_tanf_immigration_disqualified_parent import (
    certifiable_child,
    child_in_group,
    has_unknown_parent,
    may_be_sibling,
    may_be_uncertified_young_parent,
    parent_or_stepparent,
    shown_parent,
)
from policyengine_us.variables.gov.states.tx.tanf.income._stored_countable_income import (
    annual_cents,
    ordinary_countable_income,
    part_a_income,
)
from policyengine_us.variables.gov.states.tx.tanf.income.earned.tx_tanf_gross_earned_income import (
    monthly_income,
)
from policyengine_us.variables.gov.states.tx.tanf.income.unearned.tx_tanf_applied_income import (
    income_before_needs,
    remaining_income,
)
from policyengine_us.variables.gov.states.tx.tanf.income.unearned.tx_tanf_gross_child_support import (
    collects_for_others,
    settled_support_counts,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    linked_child_count,
)


def may_have_two_families(person, period):
    """Whether the children in the certified group may have no parent in common.

    § 372.104 puts a child, the parents, and the brothers and sisters in one group. The
    model has one group for each home. The ids show one family if those of each child
    name the same parent in the home. If they name the same parent elsewhere, both ids
    of every child have to be known. The only adult in a home may be the parent of one
    child and the aunt of another, so that shows nothing.
    """
    year = period.this_year
    child = child_in_group(person, period)
    # A child with a child is in the group as a parent.
    child = child & (linked_child_count(person, year, child) == 0)
    children = person.spm_unit.sum(child)
    first = person("parent_1_id", year)
    second = person("parent_2_id", year)
    one_child = person.spm_unit.max(where(child, np.arange(person.count), 0))
    one_child = one_child.astype(int)
    all_known = ~person.spm_unit.any(child & has_unknown_parent(person, period))
    first_at_home, second_at_home = co_resident_parent_indices(person, year)

    def is_parent_of_all(parent_id, at_home):
        has_parent = child & ((first == parent_id) | (second == parent_id))
        is_shared = (parent_id != 0) & (person.spm_unit.sum(has_parent) == children)
        return is_shared & ((at_home >= 0) | all_known)

    return ~(
        (children <= 1)
        | is_parent_of_all(first[one_child], first_at_home[one_child])
        | is_parent_of_all(second[one_child], second_at_home[one_child])
    )


def would_raise_grant(spm_unit, period, parameters):
    """Whether the rules for a home without unsettled income would raise its grant.

    They leave out the income of someone on SSI, round a recipient's income down, and
    let income of exactly a quarter of the budgetary needs pass.
    """
    person = spm_unit.members
    p = parameters(period).gov.states.tx.tanf
    on_ssi = person("receives_ssi", period) | (person("ssi", period) > 0)
    sources = [s for s in p.income.sources.unearned if s != "child_support_received"]
    earned = monthly_income(person, period, p.income.sources.earned)
    other = monthly_income(person, period, sources)
    support = monthly_income(person, period, ["child_support_received"])
    everyone = ordinary_countable_income(
        spm_unit, period, parameters, earned, other, support
    )
    without_ssi = ordinary_countable_income(
        spm_unit,
        period,
        parameters,
        earned * ~on_ssi,
        other * ~on_ssi,
        support * settled_support_counts(person, period),
    )
    rounds_down = spm_unit("tx_tanf_is_continuing_recipient", period)
    counted = where(rounds_down, np.floor(without_ssi), without_ssi)
    needs = spm_unit("tx_tanf_budgetary_needs", period)
    limit = needs * p.needs_standard.recognizable_needs.rate
    at_limit = everyone == limit
    if period.start.date >= date(2015, 10, 1):
        # A new applicant is tested after a third comes off, not the grant's 33%.
        expense = p.income.deductions.work_expense * MONTHS_IN_YEAR * 100
        wages = spm_unit.sum(max_(annual_cents(earned) - expense, 0))
        care = annual_cents(spm_unit("tx_tanf_dependent_care_deduction", period))
        support_deduction = min_(
            spm_unit.sum(support), p.income.deductions.child_support
        )
        unearned = max_(spm_unit.sum(other + support) - support_deduction, 0)
        part_a = part_a_income(p.income, wages, care, annual_cents(unearned))
        at_limit = where(rounds_down, at_limit, part_a == 3 * annual_cents(limit))
    return (counted < everyone) | at_limit


class tx_tanf_has_unsettled_income(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Texas TANF income depends on a fact that the entries leave open"
    definition_period = MONTH
    documentation = (
        "By law, the grant depends on who is a child's parent, and on whose income an "
        "entry is. This is true if the entries don't show it: an adult without a "
        "parent id lives with a child, a certified husband or wife may be a "
        "stepparent, the children may belong to two families, someone of a child's age "
        "who has income and no eligible status may be a child's brother or sister, a "
        "child on SSI may or may not be the child of a parent disqualified by "
        "immigration status, or "
        "child support is entered on an adult for whom it may be arrears, or who may "
        "have a child on SSI. It is also true if the ids show a stepparent or a second "
        "family in the model's one certified group, if an adult dependent outside it "
        "has income next to a disqualified parent, or if a mother under 18 is on the "
        "return of a disqualified parent with income left. The same goes for an adult "
        "in the group, such as a grandparent, beside a young parent whom SSI or "
        "immigration status keeps out of it, or who may be one, if the grant would "
        "rise. In all these homes everyone's income counts with the ordinary "
        "deductions, and the grant keeps its cents. "
        "This is false if the open fact makes no difference. A couple whom ids name as "
        "the two parents counts as that. One of them can be a stepparent, because ids "
        "name stepparents too, and no entry shows who is the legal parent."
    )
    reference = (
        "https://www.law.cornell.edu/regulations/texas/1-Tex-Admin-Code-SS-372-104",
        "https://www.law.cornell.edu/regulations/texas/1-Tex-Admin-Code-SS-372-403",
        "https://www.law.cornell.edu/regulations/texas/1-Tex-Admin-Code-SS-372-409",
        # A-221, items 4 and 5.
        "https://fhb.hhs.texas.gov/handbooks/texas-works-handbook/a-220-tanf",
    )
    defined_for = StateCode.TX

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        year = period.this_year
        p = parameters(period).gov.states.tx.tanf
        needs = p.needs_standard
        parent = person("tx_tanf_immigration_disqualified_parent", period)
        non_parent = person("tx_tanf_immigration_disqualified_non_parent", period)
        in_group = person("tx_tanf_eligible_parent", period)
        eligible_status = person("is_citizen_or_legal_immigrant", year)
        files = person("is_tax_unit_head_or_spouse", period)
        child = person("tx_tanf_age_eligible_child", period)
        group_child = certifiable_child(person, period)
        on_ssi = person("receives_ssi", period) | (person("ssi", period) > 0)
        adults = person.spm_unit.sum(files | ~child)

        # Without an id, an adult may be a parent or another relative. Income up to one
        # person's needs counts for nothing if the adult is a parent, and none counts
        # if the adult is another relative. A parent on somebody else's return keeps the
        # ordinary deductions, also under 18.
        shown = shown_parent(person, period)
        income = income_before_needs(person, period, parameters)
        own_needs = needs.budgetary_needs.caretaker_without_second_parent.calc(1)
        open_adult = (
            ~eligible_status
            & (~child | shown)
            & ~parent
            & ~non_parent
            & (income > own_needs)
        )

        # The certified group takes in every other adult who files a return. A-221: a
        # stepparent is in it only if the parent has a disability. A husband or wife
        # of someone on SSI is in it as a parent and as a stepparent. Someone whom an id
        # names counts as a parent.
        spouse = _ssi_spouse_index(person, year)
        spouse_on_ssi = (spouse >= 0) & on_ssi[spouse]
        parent_or_their_spouse = parent_or_stepparent(person, period) | (adults == 2)
        open_filer = (
            in_group & ~shown & (adults > 1) & ~(spouse_on_ssi & parent_or_their_spouse)
        )
        two_families = may_have_two_families(person, period)

        # The model also counts the income of an adult dependent outside the group.
        earned = monthly_income(person, period, p.income.sources.earned)
        unearned = monthly_income(person, period, p.income.sources.unearned)
        has_income = (earned > p.income.deductions.work_expense) | (unearned > 0)
        counted_outsider = eligible_status & ~child & ~on_ssi & ~in_group & has_income
        open_outsider = spm_unit.any(parent) & spm_unit.any(counted_outsider)

        # § 372.403(3) counts the income of a disqualified brother or sister, and A-1362
        # leaves out that of "other noncertified children".
        sibling = may_be_sibling(person, period, parameters) & ~parent & ~shown
        open_sibling = ~eligible_status & sibling & has_income

        # A-221 includes "no one else" as caretaker if the legal parent is in the home and
        # able to provide care, but the model certifies the adult who claims a young parent.
        # The home keeps its amount if the grant would rise further above the lawful one.
        beside_young_parent = spm_unit.any(in_group & ~shown) & spm_unit.any(
            may_be_uncertified_young_parent(person, period)
        )
        open_young_parent = beside_young_parent & would_raise_grant(
            spm_unit, period, parameters
        )

        # A disqualified parent's income with and without the needs of a person who may
        # be the parent's child. Above the limit, there is no grant either way. The
        # chart from October 2026 rounds a quarter of the budgetary needs.
        without, with_open = remaining_income(person, period, parameters)
        lowest = spm_unit.sum(parent * with_open)
        limit = np.ceil(
            spm_unit("tx_tanf_budgetary_needs", period) * needs.recognizable_needs.rate
        )
        open_needs = (spm_unit.sum(parent * without) > lowest) & (lowest <= limit)

        # The model certifies a mother under 18 on her parent's return as a child. By
        # A-1365, a family that is ineligible that way is tested again with only her and
        # her own child, with other limits and with the needs of the parent's children.
        claimed_parent = person("tx_tanf_eligible_child", period) & shown
        open_claimed_parent = spm_unit.any(claimed_parent) & (lowest > 0)

        # A-1326.2: support is the income of the children it is for, and arrears are the
        # caretaker's own, from which the needs of a disqualified parent come off. A
        # child on SSI may be the adult's if an id is missing.
        child_on_ssi = group_child & on_ssi
        may_be_for_child_on_ssi = (
            (linked_child_count(person, year, child_on_ssi) > 0)
            | person.spm_unit.any(child_on_ssi & has_unknown_parent(person, period))
        ) & (
            # Support that a person on SSI collects for a child on SSI never counts.
            ~on_ssi | person.spm_unit.any(group_child & ~on_ssi)
        )
        open_support = (
            (person("child_support_received", year) > 0)
            & collects_for_others(person, period)
            & (may_be_for_child_on_ssi | ~eligible_status)
        )

        open_person = (
            open_adult | open_filer | two_families | open_sibling | open_support
        )
        return spm_unit.any(group_child) & (
            spm_unit.any(open_person)
            | open_outsider
            | open_needs
            | open_claimed_parent
            | open_young_parent
        )
