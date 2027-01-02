from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ms.dhs.tanf._need_standard import (
    need_standard,
)
from policyengine_us.variables.gov.states.ms.dhs.tanf._storage_error import (
    drop_cents,
    is_at_most,
)
from policyengine_us.variables.gov.states.ms.dhs.tanf._age_limit import (
    is_under_age_limit,
    under_student_age_limit,
)
from policyengine_us.variables.gov.states.ms.dhs.tanf._child_support import (
    is_paid_child_support,
    whom_child_support_can_be_for,
)
from policyengine_us.variables.gov.states.ms.dhs.tanf.eligibility.ms_tanf_is_deprived_of_parental_support import (
    can_work,
    earnings_before_losses,
    has_another_child,
    works_full_time,
)
from policyengine_us.variables.gov.states.ms.dhs.tanf.ms_tanf_is_family_member import (
    MINIMUM_YEARS_OLDER_THAN_CHILD,
)
from policyengine_us.variables.gov.states.ms.dhs.tanf.ms_tanf_is_payee import (
    is_payee,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    group_member_indices,
    linked_child_count,
    unlinked_parent,
)


def child_support_is_open(person, period, parameters):
    """Child support that can be for somebody outside the case."""
    year = period.this_year
    limit = parameters(period).gov.states.ms.dhs.tanf.child_support_age_limit
    in_case = (
        person("ms_tanf_is_family_member", period)
        & person("is_citizen_or_legal_immigrant", year)
        & ~person("ms_tanf_receives_ssi", period)
    )
    is_entered_on_child, for_case, for_others = whom_child_support_can_be_for(
        person, period, in_case
    )
    # An explicit allocation of the entire receipt to included children
    # settles ownership even if the holder is under 21 (pp. 458, 482).
    amount = person("child_support_for_beneficiary", year).astype(np.float64)
    settled = np.zeros(person.count, dtype=bool)
    if np.any(amount > 0):
        holder = person("child_support_holder_id", year)
        ids = person("person_id", year)
        included = in_case & person("ms_tanf_meets_child_age_limit", period)
        allocated = np.zeros(person.count, dtype=np.float64)
        outside = np.zeros(person.count, dtype=bool)
        for member in group_member_indices(person.spm_unit):
            assigned = (
                (member >= 0)
                & (holder[member] == ids)
                & (ids != 0)
                & (amount[member] > 0)
            )
            outside |= assigned & ~included[member]
            allocated += where(assigned, amount[member], 0)
        receipts = person("child_support_received", year).astype(np.float64)
        settled = (
            for_case
            & ~outside
            & (allocated > 0)
            & (np.rint(allocated * 100) == np.rint(receipts * 100))
            & (person("child_support_retained", year) == 0)
        )
    # Support entered on a person under 21 can be the person's own. So can support
    # entered on somebody's child of 21 or older who isn't a parent.
    first, second = co_resident_parent_indices(person, year)
    can_be_own = is_under_age_limit(person, period, limit, child_support=True) | (
        ((first >= 0) | (second >= 0)) & ~person("is_parent", year)
    )
    return (
        is_paid_child_support(person, period)
        & ~is_entered_on_child
        & ~settled
        & (for_others | (~in_case & (can_be_own | ~for_case)))
    )


def parents_are_open(person, period, parameters):
    """A child whose entries don't show which adults here are the parents.

    Without ids, a couple, or two relatives close in age, are taken as the parents.
    The model doesn't test their hours of work. So the case is open, too, if both can
    work and one of them has 100 hours or more.
    """
    year = period.this_year
    age = person("age", year)
    related = person("is_related_to_head_or_spouse", year)
    dependent = person("is_tax_unit_dependent", year)
    is_parent = person("is_parent", year)
    spouse = person("ssi_co_resident_spouse_index", year)
    under_18 = person("ms_tanf_meets_child_age_limit", period)
    has_child_here = linked_child_count(person, year, under_18) > 0
    first, second = co_resident_parent_indices(person, year)
    has_first_id = person("parent_1_id", year) != 0
    has_second_id = person("parent_2_id", year) != 0

    def names(child, adult):
        return (adult >= 0) & ((first[child] == adult) | (second[child] == adult))

    child = np.flatnonzero(related & under_18)
    named = where(first[child] >= 0, first[child], second[child])
    can_be_second_parent = np.zeros(child.size, dtype=bool)
    candidates = np.zeros(child.size, dtype=int)
    one = two = np.full(child.size, -1)
    for member in group_member_indices(person.spm_unit):
        other = member[child]
        # A dependent less than 12 years older than the child isn't the parent.
        too_close = age[other] - age[child] < MINIMUM_YEARS_OLDER_THAN_CHILD
        possible = (other >= 0) & (other != child) & ~(dependent[other] & too_close)
        # With one parent named, another adult can be the second one. The ids can
        # show that the adult is a relative of the named parent, or the parent of
        # another child under 18. A grown child's ids don't rule the adult out.
        can_be_second_parent |= (
            possible
            & (other != named)
            & ~under_18[other]
            & ~has_child_here[other]
            & ~names(named, other)
            & ~names(other, named)
            & ~names(named, first[other])
            & ~names(named, second[other])
        )
        # Without ids, count the people who can be a parent.
        is_candidate = possible & (~under_18[other] | is_parent[other])
        two = where(is_candidate & (candidates == 1), other, two)
        one = where(is_candidate & (candidates == 0), other, one)
        candidates += is_candidate
    # A couple, or two relatives less than 12 years apart, are the two parents.
    years_apart = np.abs(age[one] - age[two])
    are_two_parents = (candidates == 2) & (
        (spouse[one] == two)
        | (related[one] & related[two] & (years_apart < MINIMUM_YEARS_OLDER_THAN_CHILD))
    )
    able = can_work(person, period, parameters)
    full_time = works_full_time(person, period, parameters)
    hours_are_open = able[one] & able[two] & (full_time[one] | full_time[two])
    is_open = np.zeros(person.count, dtype=bool)
    is_open[child] = where(
        has_first_id[child] | has_second_id[child],
        (named >= 0)
        & (has_first_id[child] != has_second_id[child])
        & can_be_second_parent,
        (candidates > 1) & ~(are_two_parents & ~hours_are_open),
    )
    return is_open


def work_is_open(person, period, parameters):
    """A child of two parents who can work and whose hours the model can't test.

    It doesn't test the hours of two parents who count without the ids. If the ids
    bring in one of them, the test is about the main earner of the 24 months before
    the application, and the model doesn't read the pay of those months. So the case
    is open if only one of the two has 100 hours or more. It is open, too, if the
    parent who earns more now has no hours. If that is the one who joins, this matters
    only next to another child: from 100 hours on, that child's case doesn't have this
    parent's income.
    If both have 100 hours or more and neither has earnings, the hours can come from
    an earlier job, or from a business at a loss.
    """
    year = period.this_year
    related = person("is_related_to_head_or_spouse", year)
    first, second = co_resident_parent_indices(person, year)
    able = can_work(person, period, parameters)
    sources = parameters(period).gov.hhs.tanf.cash.income.sources.earned
    amounts = [person(source, period) for source in sources]
    has_work = sum(amount != 0 for amount in amounts) > 0
    earnings = earnings_before_losses(person, period, parameters)
    full_time = works_full_time(person, period, parameters)
    has_two_able_parents = (
        related
        & person("ms_tanf_meets_child_age_limit", period)
        & (first >= 0)
        & (second >= 0)
        & able[first]
        & able[second]
    )
    no_hours = (
        has_work
        & (person("weekly_hours_worked", year) == 0)
        & (related | has_another_child(person, period, has_two_able_parents))
    )
    hours_are_open = (
        (full_time[first] != full_time[second])
        | (no_hours[first] & (earnings[first] >= earnings[second]))
        | (no_hours[second] & (earnings[second] >= earnings[first]))
        | (full_time[first] & (earnings[first] == 0) & (earnings[second] == 0))
    )
    return has_two_able_parents & ((related[first] & related[second]) | hours_are_open)


def is_one_of_two_sets(person, period):
    """A child next to another one whose parents here are other people.

    The manual makes two cases, and the model makes one. A parent under 18 and the
    child share a case. ``is_split_couple`` looks at the children of a couple.
    """
    year = period.this_year
    under_18 = person("ms_tanf_meets_child_age_limit", period)
    spouse = person("ssi_co_resident_spouse_index", year)
    first, second = co_resident_parent_indices(person, year)
    has_grown_parent = (
        person("is_related_to_head_or_spouse", year)
        & under_18
        & ((first >= 0) | (second >= 0))
        & ~((first >= 0) & under_18[first])
        & ~((second >= 0) & under_18[second])
    )
    child = np.flatnonzero(has_grown_parent)
    parents = (first[child], second[child])
    spouses = [where(parent >= 0, spouse[parent], -1) for parent in parents]
    is_open = np.zeros(person.count, dtype=bool)
    for member in group_member_indices(person.spm_unit):
        other = member[child]
        connected = np.zeros(child.size, dtype=bool)
        for adult in (*parents, *spouses):
            connected |= (adult >= 0) & (
                (first[other] == adult) | (second[other] == adult)
            )
        is_open[child] |= (other >= 0) & has_grown_parent[other] & ~connected
    return is_open


def income_above_need(person, period, parameters):
    """A person's countable income less the need the person adds.

    This measures unmet need before payment limits. Support entered
    on a parent for a child counts with or without the parent.
    """
    p = parameters(period).gov.states.ms.dhs.tanf
    earned = person("tanf_gross_earned_income", period)
    is_entered_on_child, _, _ = whom_child_support_can_be_for(
        person, period, person("ms_tanf_is_family_member", period)
    )
    support = person("child_support_received", period)
    return (
        max_(earned - p.income.deductions.work_expense, 0)
        + person("tanf_gross_unearned_income", period)
        - where(is_entered_on_child, 0, support)
        - p.need_standard.additional_person
    )


def payable_grant(size, gross, net, period, parameters):
    """Apply the same limits as ms_tanf without reading the resulting case."""
    p = parameters(period).gov.states.ms.dhs.tanf
    need = need_standard(size, p.need_standard).astype(np.float64)
    limit = drop_cents(need * p.income.gross_income_limit_rate, need)
    schedule = p.payment_standard
    maximum = (
        schedule.first_person
        + (size >= 2) * schedule.second_person
        + max_(size - 2, 0) * schedule.additional_person
    )
    grant = drop_cents((need - net) * p.unmet_need_rate, need)
    # Until the need table changed, only families at the old maximum
    # received the April 2021 increase (see ms_tanf).
    if "2021-04-01" <= str(period.start) < "2024-12-01":
        old = parameters("2021-03-01").gov.states.ms.dhs.tanf.payment_standard
        increase = schedule.first_person - old.first_person
        grant = where(grant >= maximum - increase, maximum, grant)
    payable = min_(grant, maximum)
    return where(
        (size > 0) & is_at_most(gross, limit) & (payable >= p.minimum_payment),
        payable,
        0,
    )


def stepparent_grants(person, period, parameters, related, belongs, step):
    """Keep the grant comparison only where the spouse may be a parent."""
    p = parameters(period).gov.states.ms.dhs.tanf
    unit = person.spm_unit
    wages = person("tanf_gross_earned_income", period).astype(np.float64)
    is_student = under_student_age_limit(
        person, period, p.income.deductions.student_disregard_age_limit
    ) & person("ms_tanf_attends_school_at_least_half_time", period)
    is_entered = has_input_for_period(person.simulation, "ms_tanf_is_payee", period)

    def wages_with_payee_among(counts):
        # As in the grant, a student's wages don't count, except the payee's (PDF
        # page 469). Without an entry, the payee depends on who is in the case, and
        # ms_tanf_is_payee can't be read here: it depends on this comparison.
        if is_entered:
            payee = person("ms_tanf_is_payee", period)
        else:
            payee = is_payee(person, period, counts)
        return where(is_student & ~payee, 0, wages)

    family = person("ms_tanf_is_family_member", period)
    earlier_wages = wages_with_payee_among(related)
    revised_wages = wages_with_payee_among(family)
    # The manual deems a stepparent's wages, also those of a student (PDF page 474).
    lawful_wages = where(step, wages, wages_with_payee_among(family & ~step))
    unearned = person("tanf_gross_unearned_income", period).astype(np.float64)
    support = person("child_support_received", period)
    on_child, for_case, _ = whom_child_support_can_be_for(person, period, belongs)
    # A parent's support for an included child counts even when SSI
    # excludes the parent. Never deem that support a second time.
    child_money = where(~on_child & for_case, support, 0)

    def net_income(earned):
        return max_(earned - p.income.deductions.work_expense, 0) + unearned

    own_need = p.need_standard.amount["1"]
    above_need = max_(net_income(lawful_wages) - child_money - own_need, 0)
    deemed = unit.sum(where(step, above_need, 0))

    def grant(members, earned, extra):
        other = unit.sum(where(~members, child_money, 0)) + extra
        gross = unit.sum(where(members, earned + unearned, 0)) + other
        countable = unit.sum(where(members, net_income(earned), 0)) + other
        return payable_grant(
            unit.sum(members).astype(int), gross, countable, period, parameters
        )

    earlier = grant(related, earlier_wages, 0)
    revised = grant(belongs, revised_wages, 0)
    lawful = grant(belongs & ~step, lawful_wages, deemed)
    # Preserve the earlier comparison for ambiguous minor spouses.
    loses_wages = unit.any(lawful_wages > revised_wages)
    exclude = (deemed == 0) & (loses_wages | ((revised < lawful) & (lawful < earlier)))
    # A missing second id can mean a parent or a stepparent. Neither
    # relationship permits disregarding the spouse's wages. When both
    # budgets rule out aid, keep the trial budget even with a surplus.
    student_spouse = step & is_student & (wages > 0)
    if np.any(student_spouse):
        as_parent = grant(belongs, where(step, wages, revised_wages), 0)
        exclude |= unit.any(student_spouse) & (lawful == 0) & (as_parent == 0)
    nearer = np.abs(earlier - lawful) < np.abs(revised - lawful)
    return nearer & ~exclude, step & exclude


def split_couple(person, period, parameters):
    """Return the fallback cases and stepparents left out of a settled case.

    A couple with children of their own and no common child can have two
    cases (PDF page 457). In a settled case an identified stepparent
    stays out. Only the trial budget surplus counts (pages 263, 474-476).
    """
    year = period.this_year
    related = person("is_related_to_head_or_spouse", year)
    under_18 = related & person("ms_tanf_meets_child_age_limit", period)
    first, second = co_resident_parent_indices(person, year)
    spouse = person("ssi_co_resident_spouse_index", year)
    belongs = person("ms_tanf_is_family_member", period) & ~person(
        "ms_tanf_receives_ssi", period
    )
    # Without an eligible status, a person's income counts in part.
    has_income = (person("tanf_gross_earned_income", period) > 0) | (
        person("tanf_gross_unearned_income", period) > 0
    )
    counts = belongs & (person("is_citizen_or_legal_immigrant", year) | has_income)
    has_child = linked_child_count(person, year, under_18) > 0
    has_common_child = (
        linked_child_count(person, year, under_18 & (first >= 0) & (second >= 0)) > 0
    )
    # The parent, or a child of the parent, counts.
    set_counts = counts | (linked_child_count(person, year, under_18 & counts) > 0)
    parent = has_child & (spouse >= 0) & ~has_common_child
    two_cases = parent & has_child[spouse] & set_counts & set_counts[spouse]
    step = (spouse >= 0) & parent[spouse] & ~has_child & counts
    if not np.any(step):
        return two_cases, step
    unit = person.spm_unit
    uncertain = unit.any(related & ~person("is_citizen_or_legal_immigrant", year))
    uncertain |= (unit("childcare_expenses", period) > 0) | unit.any(
        person("care_expenses", period, options=[DIVIDE]) > 0
    )
    # parents_are_open already checks possible adult parents. A minor
    # spouse can also be the second parent when a child's id is blank.
    missing_id = (person("parent_1_id", year) == 0) | (person("parent_2_id", year) == 0)
    incomplete_count = linked_child_count(person, year, under_18 & missing_id)
    incomplete = incomplete_count > 0
    # Each younger child names the other parent and leaves one ID open.
    # For an only child retain the earlier assumption without a count.
    limit = parameters(period).gov.states.ms.dhs.tanf.child_age_limit
    age = person("age", year)
    younger = unit.sum(age < limit)
    own = person("own_children_in_household", year)
    student_parent = (
        incomplete[spouse]
        & (age == limit)
        & person("ms_tanf_attends_school_at_least_half_time", period)
        & (
            ((younger == 1) & ((own > 0) | ~person("is_tax_unit_dependent", year)))
            | ((own == younger) & (incomplete_count[spouse] == younger))
        )
    )
    step &= ~student_parent
    child_on_ssi = (
        linked_child_count(
            person, year, under_18 & person("ms_tanf_receives_ssi", period)
        )
        > 0
    )
    # Retain the comparison for two minor spouses with a child on SSI.
    compare = (
        step
        & ~uncertain
        & under_18
        & (incomplete[spouse] | (under_18[spouse] & child_on_ssi[spouse]))
    )
    fallback = two_cases | (step & uncertain)
    exclude = step & ~uncertain & ~compare
    if np.any(compare):
        keep_earlier, leave_out = stepparent_grants(
            person, period, parameters, related, belongs, step
        )
        fallback |= compare & keep_earlier
        exclude |= compare & leave_out
    return fallback, exclude


def lacks_an_adult(person, period, parameters):
    """A child next to a child on SSI, without a parent or an adult relative here.

    By the manual, there is no grant without a parent or another adult relative (PDF
    page 259), and the model pays one. So the case is open if leaving out the child on
    SSI raises that grant. It is open, too, if a parent under 18 lives here, because
    that parent's case is another one.
    """
    year = period.this_year
    related = person("is_related_to_head_or_spouse", year)
    belongs = person("ms_tanf_is_family_member", period)
    under_18 = person("ms_tanf_meets_child_age_limit", period)
    child_on_ssi = related & under_18 & person("ms_tanf_receives_ssi", period)
    is_parent = person("is_parent", year)
    first, second = co_resident_parent_indices(person, year)
    # Without both ids, a parent whose children no id names can be the parent.
    has_both_ids = (person("parent_1_id", year) != 0) & (
        person("parent_2_id", year) != 0
    )
    has_no_parent_here = (
        (first < 0)
        & (second < 0)
        & ~is_parent
        & (has_both_ids | ~person.spm_unit.any(unlinked_parent(person, year)))
    )
    above_need = income_above_need(person, period, parameters)
    raises_grant = person.spm_unit.sum(where(child_on_ssi, above_need, 0)) > 0
    return (
        related
        & under_18
        & ~child_on_ssi
        & has_no_parent_here
        & ~person.spm_unit.any((related | belongs) & ~under_18)
        & person.spm_unit.any(child_on_ssi)
        & (raises_grant | person.spm_unit.any(is_parent & under_18))
    )


class ms_tanf_case_is_unsettled(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Mississippi TANF case that the entries leave open"
    documentation = (
        "True in six cases in which the entries, or this model's rules, don't "
        "settle the grant by law. "
        "Every relative with an eligible status then counts, with all income, also "
        "on SSI, and a high school student of 18 counts as a child. It isn't true "
        "for every such family. In a settled case an identified stepparent "
        "stays out and only the trial budget surplus counts. "
        "(1) Child support is entered on an adult, or on a parent under "
        "18, and somebody it can be for is outside the case. Enter the support on "
        "each child it is for. (2) A child's parent ids name one parent, and "
        "another adult here can be the second one, also if a grown child's ids name "
        "that adult; or a child has no ids, and the "
        "people who can be the parents aren't one person or a couple. Enter the "
        "ids. If the second parent lives elsewhere, enter an id that nobody here "
        "has. (3) The ids name two parents who can both work and who count without "
        "the ids, because the model doesn't test their hours of work. If one of them "
        "is marked as not related, the case is open while one of them has 100 hours "
        "a month or more and the other doesn't. The test is about the parent who "
        "earned more in the 24 months before the application. The model doesn't read "
        "the pay of those months, and employment_income_last_year covers only one "
        "year. The case is open, too, while the parent who counts without the ids "
        "works, earns at least as much as the other one and has no "
        "weekly_hours_worked, or while both have 100 hours or more and neither has "
        "earnings. It is also open while the parent who joins earns at least as "
        "much, has no hours entered, and another child would still qualify the "
        "family. A couple, or two relatives "
        "less than 12 years apart, can be the parents of a child without ids. If "
        "both can work, the case is open while one of them has 100 hours a month or "
        "more. Without an entry for the hours, it isn't open. (4) Two sets of children "
        "have different parents here, because the model makes one case of them and "
        "the manual makes two. That holds for a couple with a child each and no common "
        "child, too, unless one of the two and this parent's children are all left out, "
        "for example for SSI. (5) A stepfamily has care costs or a relative "
        "without eligible immigration status. The earlier grant also applies "
        "when nearer the manual's amount for a minor spouse with an incomplete "
        "parent link or two minor spouses with a child on SSI. "
        "(6) A child lives with a child on SSI and without a parent or an adult "
        "relative. By law, there is no grant. It is true if leaving out the child on SSI "
        "raises the grant, or if a parent under 18 lives there, too."
    )
    definition_period = MONTH
    defined_for = StateCode.MS
    reference = (
        "https://www.sos.ms.gov/adminsearch/ACCode/00000330c.pdf#page=152",
        "https://www.sos.ms.gov/adminsearch/ACCode/00000330c.pdf#page=228",
        "https://www.sos.ms.gov/adminsearch/ACCode/00000330c.pdf#page=192",
        "https://www.sos.ms.gov/adminsearch/ACCode/00000330c.pdf#page=259",
        "https://www.sos.ms.gov/adminsearch/ACCode/00000330c.pdf#page=263",
        "https://www.sos.ms.gov/adminsearch/ACCode/00000330c.pdf#page=456",
        # PDF pages 474-476
        "https://www.sos.ms.gov/adminsearch/ACCode/00000330c.pdf#page=474",
        "https://www.sos.ms.gov/adminsearch/ACCode/00000330c.pdf#page=970",
        "https://www.sos.ms.gov/adminsearch/ACCode/00000330c.pdf#page=482",
    )

    def formula_2015(spm_unit, period, parameters):
        # The model works out these grants from 2015 on. Before that, limits that this
        # formula reads have no value.
        person = spm_unit.members
        return spm_unit.any(
            child_support_is_open(person, period, parameters)
            | parents_are_open(person, period, parameters)
            | work_is_open(person, period, parameters)
            | is_one_of_two_sets(person, period)
            | split_couple(person, period, parameters)[0]
            | lacks_an_adult(person, period, parameters)
        )
