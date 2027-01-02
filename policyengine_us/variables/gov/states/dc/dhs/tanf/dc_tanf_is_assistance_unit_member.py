from policyengine_us.model_api import *
from policyengine_us.tools.general import has_input_for_period
from policyengine_us.tools.marital_units import couples_by_household
from policyengine_us.tools.parameters import FIRST_MODELED_YEAR
from policyengine_us.variables.gov.states.dc.dhs.dc_pap_eligible_child import (
    within_child_age_limit,
)
from policyengine_us.variables.gov.states.dc.dhs.gac.dc_gac_countable_resources import (
    dc_cash_assets,
)
from policyengine_us.variables.gov.states.dc.dhs.tanf.income.dc_tanf_excluded_student_age_dependent import (
    outside_unit_by_student_age,
)
from policyengine_us.variables.gov.states.nj.njdhs.wfnj.income._deeming import (
    entered_for,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    PARENT_AGE_GAP as LINKED_PARENT_AGE_GAP,
    group_member_indices,
    has_parent_ids,
    linked_child_count,
)


# A parent is at least this much older than a child. In 2023, 1,766 of 3,596,017
# births were to mothers under 15:
# https://www.cdc.gov/nchs/data/nvsr/nvsr74/nvsr74-1.pdf#page=16
PARENT_AGE_GAP = 15
# Above the highest age of a dependent child, a student of 18.
CHILD_AGE_LIMIT = 19
# Below this age a child needs no school attendance (§ 4-201.01(5A)(A)).
MINOR_AGE_LIMIT = 18
# D.C. Law 12-241's limit for students, which dc_pap_eligible_child reads.
FIRST_STUDENT_LIMIT_YEAR = 1999

# 7 CFR 271.2 counts somebody as disabled by each of these alone: disability
# insurance (2) and a veteran's total rating (6).
PROOF_OF_DISABILITY = [
    "social_security_disability",
    # Another family's entry of the amount above sets it to zero here.
    "social_security_disability_reported",
    "is_fully_disabled_service_connected_veteran",
    "is_permanently_disabled_veteran",
]
# These can be for a disability, but the entry doesn't tell. A survivor also
# needs a permanent disability or regular aid (8)-(9).
DISABILITY_BENEFITS = [
    "social_security",
    "veterans_benefits",
    "disability_benefits",
    "railroad_benefits",
    "pension_income",
    "general_assistance",
    "is_surviving_spouse_of_disabled_veteran",
    "is_surviving_child_of_disabled_veteran",
]


def dc_tanf_receives_ssi(person, period):
    """Reported receipt counts too: the model can work out $0 for a recipient."""
    return (person("ssi", period) > 0) | person("receives_ssi", period)


def dc_tanf_raises_savings_limit(person, period, parameters):
    """Whether somebody is elderly or disabled as SNAP's savings limit has it.

    A disability counts by the benefit or rating for it (7 CFR 271.2), so a
    reported disability without any such entry doesn't raise the limit.
    """
    year = period.this_year
    home = person.spm_unit
    age = person("age_in_month", period)
    elderly = age >= parameters(period).gov.usda.elderly_age_threshold
    proven = add(person, year, PROOF_OF_DISABILITY) > 0
    receives_ssi = dc_tanf_receives_ssi(person, period)
    benefit = receives_ssi | (add(person, year, DISABILITY_BENEFITS) > 0)
    # A total for the home can hold savings of somebody on SSI who lists none.
    # Nobody can tell whose they are, so there a reported disability is enough.
    accounts = dc_cash_assets(person, period)
    total = home("spm_unit_cash_assets", year).astype(np.float64)
    unlisted = np.round(total - home.sum(accounts), 2) > 0
    unclear = unlisted & home.any(receives_ssi & (accounts == 0))
    return elderly | proven | (person("is_disabled", year) & (benefit | unclear))


def dc_tanf_unrelated_child(person, period):
    """A child of the program's age who is no relative of the filers.

    dc_gac_eligible_child leaves out an unrelated child on SSI and a minor who
    cares for the others, so it doesn't tell who is unrelated.
    """
    return person("dc_pap_eligible_child", period) & ~person(
        "is_related_to_head_or_spouse", period
    )


def dc_tanf_unrelated_dependent(person, period):
    # D.C. Code § 4-205.15(a), (d) excludes unrelated dependents even
    # when they do not qualify for General Assistance for Children.
    if period.start.year < FIRST_STUDENT_LIMIT_YEAR:
        # The ages of a child can't be tested yet, so only an entry of this input
        # or of dc_pap_eligible_child tells.
        return person("dc_gac_eligible_child", period)
    year = period.this_year
    claimed = person("is_tax_unit_dependent", period) & ~person(
        "is_related_to_head_or_spouse", period
    )
    if not claimed.any():
        return claimed
    # (a)(1) keeps both parents of a related child in the unit, also when one
    # parent claims the other. A child count above the number of claimed,
    # unrelated people of a child's age shows such a parent too, unless the
    # child already names two parents. An adult whose entries leave it open
    # stays in the unit: the other parent's count doesn't tell. A child in the
    # General Assistance for Children unit isn't taken for a parent this way.
    age = person("age", year)
    # At 18 only a full-time secondary student is a dependent child
    # (§ 4-201.01(5A)). So a dependent of 18 who has left school doesn't show
    # who is a parent in the unit.
    grown = person("dc_tanf_excluded_student_age_dependent", period)
    young = ~claimed & (age < CHILD_AGE_LIMIT)
    child = young & ~grown
    # For an entered parent the same holds for everybody of 18, also on a return
    # of their own, pregnant or without an accepted immigration status. As in
    # dc_pap_eligible_child, only a person's own entry makes school part time.
    status = person("dc_pap_full_time_secondary_student", period)
    full_time = person("is_full_time_student", year)
    part_time = entered_for(person, "is_full_time_student", year) & ~full_time
    attends = person("is_in_secondary_school", year) & ~part_time
    minor = child & (
        (person("age_in_month", period) < MINOR_AGE_LIMIT)
        | where(status == -1, attends, status == 1)
    )
    open_slot = (person("parent_1_id", year) == 0) | (person("parent_2_id", year) == 0)
    own_related = np.zeros(person.count, dtype=bool)
    # A count can also describe an adopted child who is closer in age.
    reported_related = np.zeros(person.count, dtype=bool)
    unrelated_children = np.zeros(person.count)
    possible_child = np.zeros(person.count, dtype=bool)
    other_child = np.zeros(person.count, dtype=bool)
    for member in group_member_indices(person.spm_unit):
        gap = age - age[member]
        younger = (member >= 0) & (gap >= PARENT_AGE_GAP)
        any_younger = (member >= 0) & (gap > 0)
        own_related |= younger & child[member] & open_slot[member]
        reported_related |= any_younger & child[member] & open_slot[member]
        unrelated_children += younger & claimed[member] & open_slot[member]
        possible_child |= (
            (member >= 0)
            & (gap >= LINKED_PARENT_AGE_GAP)
            & minor[member]
            & open_slot[member]
        )
        other_child |= any_younger & claimed[member] & open_slot[member]
    # A child whose two parents are other people explains no count.
    unrelated_children += linked_child_count(person, year, claimed & ~open_slot)
    count = person("own_children_in_household", year)
    # is_parent means a child at home. Without a count or a linked child it is an
    # entry. It counts only if no unrelated child at home can be meant.
    entered_parent = (
        person("is_parent", year)
        & (count == 0)
        & (linked_child_count(person, year) == 0)
        & ~person("dc_pap_eligible_child", period)
        & possible_child
        & ~other_child
    )
    left_open = (unrelated_children == 0) & ~person("dc_pap_eligible_child", period)
    # The link of an older child who has left school isn't enough alone. With a
    # younger child whose parents aren't both named, it leaves the question open.
    linked = linked_child_count(person, year, young) > 0
    parent = (
        (linked_child_count(person, year, child) > 0)
        | (reported_related & (linked | (count > unrelated_children)))
        | (own_related & left_open)
        | entered_parent
    )
    return claimed & ~parent


def dc_tanf_earlier_sanction_rate(parameters, period):
    """The work sanction's share a year ahead: the model had it a year early."""
    p = parameters(period.offset(1, "year")).gov.states.dc.dhs.tanf
    return p.work_requirement.sanction.rate


def dc_tanf_parent_entries(person, period, child):
    """Read what ages and parent entries say about the children in a home.

    Returns, for each person, whether they are old enough to be a parent of one of
    the children, whether an entry shows that they are, whether the ids of all
    children name both parents and none is the person, and whether the entries show
    that all children in the home are one family.
    """
    year = period.this_year
    home = person.spm_unit
    age = person("age", year)
    ids = [person(name, year) for name in ("parent_1_id", "parent_2_id")]
    unrelated = dc_tanf_unrelated_dependent(person, period)
    children = home.sum(child)
    younger = np.zeros(person.count)
    younger_children = np.zeros(person.count)
    siblings = np.zeros(person.count)
    for member in group_member_indices(home):
        here = (member >= 0) & ~unrelated[member]
        far_younger = here & (age - age[member] >= PARENT_AGE_GAP)
        younger += far_younger
        younger_children += far_younger & child[member]
        shared_ids = [(a != 0) & (a == b[member]) for a in ids for b in ids]
        siblings += here & child[member] & np.any(shared_ids, axis=0)
    # own_children_in_household also counts grown children, such as the mother
    # who lives with a grandparent. So the count shows a parent of the children
    # only if it covers everybody in the home who is young enough.
    own_children = person("own_children_in_household", year)
    # A grown child who names this parent uses up one place in the count,
    # even when their ages are less than the assumed parent age gap apart.
    grown = linked_child_count(person, year, age >= CHILD_AGE_LIMIT)
    parent_of_all = (
        ~child & (own_children >= younger) & (own_children - grown >= max_(children, 1))
    )
    # One family also has a child who shares a parent with each of the others.
    one_family = home.any(parent_of_all | (child & (siblings == children)))
    linked = linked_child_count(person, year, child) > 0
    parent_unknown = child & ((ids[0] == 0) | (ids[1] == 0))
    parent = parent_of_all | linked
    named = (children > 0) & ~home.any(parent_unknown)
    # With one child and one resident parent named, an explicit parent
    # entry can fill the remaining slot if only that child fits the age
    # gap. This evidence is independent of who reports a contribution.
    entered = (
        person("is_parent", year)
        & (own_children == 0)
        & (linked_child_count(person, year) == 0)
        & ~unrelated
        & (younger == 1)
        & (younger_children == 1)
    )
    pair = (
        (children == 1)
        & home.any(parent_unknown)
        & home.any(linked)
        & (home.sum(entered) == 1)
    )
    parent |= pair & entered
    named |= pair
    others_named = named & ~child & ~parent
    return younger_children > 0, parent, others_named, one_family


def dc_tanf_parent_spouse(person, year, linked):
    """Use the same marriage evidence for membership and contributions."""
    home = person.spm_unit
    together = person.tax_unit("cohabitating_spouses", year)
    spouse = person.marital_unit.any(linked) | (together & home.any(linked & together))
    hh_head = person("is_household_head", year)
    hh_spouse = person("is_household_spouse", year)
    spouse |= (hh_spouse & home.any(linked & hh_head)) | (
        hh_head & home.any(linked & hh_spouse)
    )
    # A family or a single return identifies the pair only with two adults.
    adult = person("age", year) >= CHILD_AGE_LIMIT
    counted = adult | linked
    two_adults = (home.sum(adult) == 2) | (home.sum(counted) == 2)
    married = home.any(together)
    if has_input_for_period(person.simulation, "is_married", year):
        married = married | person.family("is_married", year)
        family = person.family
        pair = (family.sum(adult) == 2) | (family.sum(counted) == 2)
        spouse |= family("is_married", year) & pair & family.any(linked)
    spouse |= two_adults & home.any(linked) & married
    # Tax roles in another home can hide a couple. Match partners within
    # each copy of the households when a simulation has several points.
    couples = couples_by_household(person.simulation)
    if couples is not None:
        partner, _ = couples
        paired = linked.reshape(-1, len(partner))[:, partner]
        spouse |= ((partner >= 0) & paired).ravel()
    return spouse


class dc_tanf_is_assistance_unit_member(Variable):
    value_type = bool
    entity = Person
    label = "Member of the DC Temporary Assistance for Needy Families (TANF) assistance unit"
    definition_period = MONTH
    reference = (
        "https://code.dccouncil.gov/us/dc/council/code/sections/4-205.15#(e)(1)",
        "https://code.dccouncil.gov/us/dc/council/code/sections/4-205.15#(a)",
        "https://code.dccouncil.gov/us/dc/council/code/sections/4-205.15#(d)",
        "https://dhs.dc.gov/sites/default/files/dc/sites/dhs/page_content/attachments/ESA_Policy_Manual_Combined.pdf#page=92",
        "https://dhs.dc.gov/sites/default/files/dc/sites/dhs/page_content/attachments/ESA_Policy_Manual_Combined.pdf#page=101",
        # Section 1.12, multiple generations in the home.
        "https://dhs.dc.gov/sites/default/files/dc/sites/dhs/page_content/attachments/ESA_Policy_Manual_Combined.pdf#page=104",
    )
    defined_for = StateCode.DC

    def formula(person, period, parameters):
        p = parameters(period).gov.states.dc.dhs.tanf
        limits = parameters(period).gov.usda.snap.asset_test.limit
        year = period.this_year
        # D.C. Code 4-205.15(e)(1) excludes "an individual who receives SSI
        # benefits", a parent or a child.
        receives_ssi = dc_tanf_receives_ssi(person, period)
        unrelated = dc_tanf_unrelated_dependent(person, period)
        if period.start.year < FIRST_MODELED_YEAR:
            # The limit for savings starts then. Without it the tests below can't
            # be made, and everybody else counts.
            return ~unrelated
        home = person.spm_unit
        child = person("dc_pap_eligible_child", period)
        related_child = child & ~unrelated
        old_enough, parent, others_named, one_family = dc_tanf_parent_entries(
            person, period, related_child
        )
        head_or_spouse = person("is_tax_unit_head_or_spouse", period)
        claims = head_or_spouse & person.tax_unit.any(related_child)

        # An adult who claims only an unrelated child isn't in the unit of a child
        # who lives with a parent (4-205.15(a) and (d)). The model leaves that adult
        # out if the parent gets SSI and the entries show who the parents are. A
        # count of 0 is an answer only if somebody else at home has a count.
        own_children = person("own_children_in_household", year)
        # An explicit is_parent in another home can replace inferred
        # values with false. Preserve this family's own links and counts.
        linked_count = linked_child_count(person, year)
        is_parent = (
            person("is_parent", year) | parent | (own_children > 0) | (linked_count > 0)
        )
        counted = home.any(~child & (own_children > 0))
        if has_input_for_period(person.simulation, "is_parent", year):
            counted = counted | home.any(~child & person("is_parent", year))
        no_parent = others_named | (counted & ~is_parent & (own_children == 0))
        stranger = (
            head_or_spouse
            & person.tax_unit.any(unrelated)
            & ~claims
            & ~receives_ssi
            & no_parent
            & home.any(receives_ssi & (claims | parent))
        )
        # A parent lives here, and both ids of every child of the unit name other
        # people than this adult. A caretaker relative joins the unit only if neither
        # parent lives in the home (4-205.15(d)). An adult who is pregnant can qualify
        # alone, and a stepparent is in the unit by (a)(1A). Every adult beside a parent
        # who is a minor stays, at 18 a full-time high school student (4-201.01(5A)).
        # That parent is a child too, so the minor's own parent, or a relative who looks
        # after the minor, can share one unit with the minor and the baby (ESA Policy
        # Manual, part IV, 1.4 and 1.12). If not, the income of the minor's own parent
        # counts by 4-205.22(d)(1).
        linked = linked_child_count(person, year, related_child) > 0
        young = within_child_age_limit(person, period, parameters)
        minor = linked & young
        # The income and savings of a parent on SSI count by 4-205.11(b), but the model
        # can still leave them out. A home where they matter keeps its result.
        on_ssi = linked & receives_ssi
        money = add(
            person,
            period,
            ["dc_tanf_gross_earned_income", "dc_tanf_gross_unearned_income"],
        )
        own_savings = dc_cash_assets(person, period)
        family_savings = home.sum(own_savings * (linked | related_child))
        parent_counts = home.any(on_ssi & (money > 0)) | (
            home.any(on_ssi & (own_savings > 0))
            & (np.round(family_savings, 2) > limits.standard)
        )
        # An extra child in the count may name a stepparent instead.
        # Grown children who name this adult already explain their share. An entry
        # of is_parent that neither a count nor an id explains means a child too,
        # such as a student of 18 with a tax return of their own.
        more_children = (own_children > linked_count) | (
            person("is_parent", year) & (own_children == 0) & (linked_count == 0)
        )
        # A minor with a tax return of their own can be a dependent child, or the
        # brother or sister of one, too (4-201.01(5A), 4-205.15(a)(2)). Whoever that
        # minor's id names is a parent in this family or in a second one, and stays.
        own_return = young & ~person("is_tax_unit_dependent", period)
        named_by_minor = linked_child_count(person, year, own_return) > 0
        # A separately filing sibling may also have a parent here. With one
        # ID missing, the entries cannot distinguish that parent from a guest.
        open_parent = own_return & (
            (person("parent_1_id", year) == 0) ^ (person("parent_2_id", year) == 0)
        )
        spouse = dc_tanf_parent_spouse(person, year, linked)
        stranger |= (
            others_named
            & home.any(linked)
            & ~parent_counts
            & ~claims
            & ~receives_ssi
            & ~unrelated
            & (person("age", year) >= CHILD_AGE_LIMIT)
            & ~young
            & ~person("is_pregnant", year)
            & ~spouse
            & ~more_children
            & ~named_by_minor
            & ~home.any(open_parent)
            & ~home.any(minor)
        )

        # A parent is in the unit. A grown child or another relative isn't, but the
        # model counts them. For somebody without a child on their own tax return,
        # only own_children_in_household or a parent id tells which.
        settled_spouse = spouse & home.any(linked & ~receives_ssi)
        unknown = (
            person("dc_tanf_is_possible_relative", period) & ~stranger & ~settled_spouse
        )
        unknown_adult = home.any(unknown & ~receives_ssi)
        # Until that is entered, people on SSI stay in the unit if the income of
        # either one, or the hours of the person on SSI, can change the grant.
        # Otherwise a relative's wages would count against a smaller payment.
        income = add(
            person,
            period,
            [
                "dc_tanf_earned_income_after_disregard_person",
                "dc_tanf_gross_unearned_income",
            ],
        )
        hours = person("weekly_hours_worked", year)
        matters = (receives_ssi & ((income > 0) | (hours > 0))) | (
            unknown & (income > 0)
        )
        # The same goes for child support above the disregard, if some of it is
        # from a person on SSI who may be no parent of the children at home.
        support = person("child_support_received", year).astype(np.float64) * ~stranger
        disregard = p.income.deductions.child_support
        above_disregard = np.round(home.sum(support) / 12, 2) > disregard
        # An adult's entry doesn't identify the beneficiary when only some
        # children receive SSI. Entries on the children settle their shares.
        mixed = home.any(related_child & receives_ssi) & home.any(
            related_child & ~receives_ssi
        )
        support_unknown = above_disregard & (
            home.any(unknown & receives_ssi & (support > 0))
            | (mixed & home.any(~child & (support > 0)))
        )
        # And for savings, if an adult who may be no parent has some of them and only
        # the age or disability of a person on SSI keeps the total under the limit.
        accounts = dc_cash_assets(person, period)
        outside = receives_ssi | unrelated | stranger
        savings = home.sum(accounts * ~outside)
        over_limit = np.round(savings, 2) > limits.standard
        savings_unknown = home.any(unknown & ~outside & (accounts > 0)) & over_limit
        # A pooled total can hide an SSI recipient's savings. Keep the
        # higher limit until their accounts are listed or the rest fits.
        higher_limit = dc_tanf_raises_savings_limit(person, period, parameters)
        pooled_unknown = np.zeros(person.count, dtype=bool)
        if has_input_for_period(person.simulation, "spm_unit_cash_assets", year):
            total = home("spm_unit_cash_assets", year).astype(np.float64)
            rest = np.round(np.round(total, 2) - home.sum(accounts * outside), 2)
            pooled_unknown = (
                home.any(receives_ssi & higher_limit & ~unrelated)
                & ~home.any(higher_limit & ~outside)
                & home.any(receives_ssi & ~unrelated & (accounts == 0))
                & (rest > limits.standard)
            )
            savings = where(total > 0, rest, savings)
            # The listed accounts can add up to the whole total. Then nobody on
            # SSI can have savings that the entries leave open.
            unlisted = np.round(np.round(total, 2) - home.sum(accounts), 2) > 0
            pooled_unknown = pooled_unknown & unlisted

        # A pooled amount replaces the individual accounts for both units.
        over_limit = np.round(savings, 2) > limits.standard
        enrolled = home("is_tanf_enrolled", period)
        work = p.work_requirement
        age = person("age_in_month", period)
        exempt = (age > work.work_exempted.elderly_age_threshold) | person(
            "is_full_time_college_student", period
        )
        infant = age < work.work_exempted.infant_age_threshold
        care = home("dc_tanf_childcare_deduction", period)
        table = p.standard_payment

        def grant(members, resources, rate):
            """Monthly payment for a proposed unit, before choosing membership."""
            size = home.sum(members)
            standard = table.amount[np.clip(size, 0, table.max_unit_size).astype(int)]
            heads = members & head_or_spouse
            joint = person.tax_unit.any(heads & ~person("is_tax_unit_head", period))
            infant_exempt = ~joint & home.any(infant & (~unrelated | ~enrolled))
            required = work.required_hours
            youngest = home.min(where(unrelated & enrolled, np.inf, age))
            enough = where(
                home.sum(heads) > 1,
                home.sum(heads * hours) >= required.two_parents.amount,
                hours >= required.single_parent.amount.calc(youngest),
            )
            fails = home.any(heads & ~exempt & ~infant_exempt & ~enough)
            limit = where(
                home.any(members & higher_limit),
                limits.elderly_disabled,
                limits.standard,
            )
            own_support = home.sum(support * members) / 12
            outside_support = (
                home.sum(support * (~members & receives_ssi & ~child & head_or_spouse))
                / 12
            )
            counted = home.sum(income.astype(np.float64) * members) - own_support
            counted = counted + max_(own_support + outside_support - disregard, 0)
            net = max_(standard - max_(counted - care, 0), 0)
            eligible = (np.round(resources, 2) <= limit) & (enrolled | ~fails)
            return where(eligible, net * where(fails, 1 - rate, 1), 0)

        # Everybody together can be over the limit too, with the savings of people on SSI.
        savings_of_ssi = accounts * (receives_ssi & ~unrelated)
        limit_of_all = where(
            home.any(higher_limit & ~unrelated),
            limits.elderly_disabled,
            limits.standard,
        )
        savings_of_all = np.round(savings + home.sum(savings_of_ssi), 2)
        all_over_limit = savings_of_all > limit_of_all
        # Compare with the grant if the possible relative were left out.
        # Keep the smaller unit on ties and when it already pays nothing.
        smaller = ~outside
        larger = ~unrelated
        without_relative = smaller & ~unknown
        regular = work.sanction.rate
        small_grant = grant(smaller, savings, regular)
        large_grant = grant(larger, savings_of_all, regular)
        target = grant(
            without_relative,
            savings - home.sum(accounts * (unknown & smaller)),
            regular,
        )
        claims_other = unknown & head_or_spouse & person.tax_unit.any(unrelated)
        closer = abs(large_grant - target) < abs(small_grant - target)
        # With no countable income of the separate filer, restoring the
        # SSI parent would offset nothing. Otherwise compare both grants.
        only_other_claims = home.any(claims_other) & ~home.any(
            unknown & ~receives_ssi & ~claims_other
        )
        filer_income = home.any(claims_other & (income > 0))
        matters = matters & (
            ~only_other_claims | (filer_income & (small_grant > 0) & closer)
        )
        savings_count = (
            unknown_adult
            & home.any(unknown & (savings_of_ssi > 0))
            & all_over_limit
            & closer
        )

        # A relative who claims a child is in the unit only on request (4-205.15(d)).
        # Two parent ids that name other people show such a relative.
        relative = claims & others_named & ~receives_ssi
        # Two families in one home are two units (4-205.15(a)). The model pays them
        # as one, so a smaller size would pay them even less. That may be so if the
        # children are on two tax returns, if another adult who could be a parent
        # lives with two or more children, if parent entries don't make the children
        # one family, or if the other adult is pregnant.
        other_adult = ~child & ~claims & ~stranger
        returns = home.sum(claims & person("is_tax_unit_head", period))
        with_ids = related_child & has_parent_ids(person, year)
        entered = is_parent | with_ids
        several = (home.sum(related_child) > 1) & (
            (returns > 1) | home.any((other_adult & old_enough) | entered)
        )
        pregnant = person("is_pregnant", year) & other_adult & ~parent & ~receives_ssi
        two_families = (several & ~one_family) | home.any(pregnant)
        # When a parent lives here and files separately, claiming the child
        # does not put a relative in the parent's unit (§ 4-205.15(a), (d)).
        # Keep the caretaker when neither parent lives here. Use the actual
        # unit size so a grant below the minimum still counts as withheld.
        outside_relative = (
            relative
            & home.any(parent)
            & ~person.tax_unit.any(parent)
            & ~two_families
            & ~home.any(receives_ssi)
            & ~person("is_pregnant", year)
        )
        # A separate filer may be the second parent when the child names
        # only the parent on SSI. A sanction alone cannot put both in the unit.
        other_filer = (
            unknown & ~receives_ssi & head_or_spouse & ~person.tax_unit.any(child)
        )
        linked_only = (
            home.any(parent & receives_ssi)
            & home.any(other_filer & old_enough & ~others_named)
            & ~home.any(parent & ~receives_ssi)
        )
        early = dc_tanf_earlier_sanction_rate(parameters, period)
        sanctioned_grant = grant(larger, savings_of_all, early)
        # dc_tanf_work_sanction_rate makes the early cut only if it leaves the
        # payment for the children and an exempt caregiver without SSI.
        kept = (related_child | (claims & exempt)) & ~receives_ssi
        kept_size = min_(home.sum(kept), table.max_unit_size).astype(int)
        cut_applies = np.round(sanctioned_grant, 2) >= table.amount[kept_size]
        sanction_unknown = (
            enrolled
            & ~home.any(infant)
            & home.any(other_filer)
            & ~linked_only
            & ~all_over_limit
            & ~over_limit
            & cut_applies
            & (sanctioned_grant < small_grant)
            & (abs(sanctioned_grant - target) < abs(small_grant - target))
        )
        unsettled = home.any(child) & (
            (unknown_adult & home.any(matters))
            | support_unknown
            | savings_unknown
            | savings_count
            | pooled_unknown
            | home.any(relative)
            | two_families
            | sanction_unknown
        )
        # At 18 only a full-time secondary student is a qualifying sibling.
        outside = outside_unit_by_student_age(person, period, parameters)
        return (
            (~receives_ssi & ~stranger | unsettled)
            & ~unrelated
            & ~outside
            & ~outside_relative
        )
