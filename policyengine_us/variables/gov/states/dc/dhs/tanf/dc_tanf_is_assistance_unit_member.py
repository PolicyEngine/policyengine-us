from policyengine_us.model_api import *
from policyengine_us.tools.general import has_input_for_period
from policyengine_us.tools.parameters import FIRST_MODELED_YEAR
from policyengine_us.variables.gov.states.dc.dhs.gac.dc_gac_countable_resources import (
    dc_cash_assets,
)
from policyengine_us.variables.gov.states.dc.dhs.tanf.income.dc_tanf_excluded_student_age_dependent import (
    outside_unit_by_student_age,
)
from policyengine_us.variables.gov.states.dc.dhs.tanf.income.dc_tanf_countable_income import (
    dc_tanf_person_income,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    group_member_indices,
    has_parent_ids,
    linked_child_count,
)


# A parent is at least this much older than a child. In 2023, 1,766 of 3,596,017
# births were to mothers under 15:
# https://www.cdc.gov/nchs/data/nvsr/nvsr74/nvsr74-1.pdf#page=16
PARENT_AGE_GAP = 15


def dc_tanf_receives_ssi(person, period):
    """Reported receipt counts too: the model can work out $0 for a recipient."""
    return (person("ssi", period) > 0) | person("receives_ssi", period)


def dc_tanf_earlier_sanction_rate(parameters, period):
    """The work sanction's share a year ahead: the model had it a year early."""
    p = parameters(period.offset(1, "year")).gov.states.dc.dhs.tanf
    return p.work_requirement.sanction.rate


def dc_tanf_parent_evidence(person, period):
    """Resolve one family from the TANF children's own links or two reports."""
    year = period.this_year
    home = person.spm_unit
    minor = person("dc_pap_eligible_child", period)
    child = minor & ~person("dc_gac_eligible_child", period)
    first = person("parent_1_id", year)
    second = person("parent_2_id", year)
    complete = (first != 0) & (second != 0) & (first != second)
    linked = linked_child_count(person, year, child)
    children = home.sum(child)
    # A shared parent can live elsewhere. Do not combine separate families.
    shares = np.zeros(person.count, dtype=int)
    for row in group_member_indices(home):
        same = (
            (first == first[row])
            | (first == second[row])
            | (second == first[row])
            | (second == second[row])
        )
        shares += (row >= 0) & child[row] & same
    named = ~home.any(child & ~complete) & home.any(child & (shares == children))
    # Inferred is_parent includes links from GAC and grown children.
    reported = np.zeros(person.count, dtype=bool)
    if has_input_for_period(person.simulation, "is_parent", year):
        reported = person("is_parent", year) & ~minor
    pair = (
        (children == 1)
        & (home.sum(reported) == 2)
        & ~home.any(
            (child & has_parent_ids(person, year))
            | (reported & (linked_child_count(person, year) > linked))
        )
    )
    parent = (named & (linked > 0)) | (pair & reported)
    return parent, home.any(parent) & ~parent & ~minor


def dc_tanf_identified_parent(person, period):
    return dc_tanf_parent_evidence(person, period)[0]


def dc_tanf_identified_nonparent(person, period):
    return dc_tanf_parent_evidence(person, period)[1]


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
    gac_child = person("dc_gac_eligible_child", period)
    children = home.sum(child)
    younger = np.zeros(person.count)
    younger_children = np.zeros(person.count)
    siblings = np.zeros(person.count)
    for member in group_member_indices(home):
        here = (member >= 0) & ~gac_child[member]
        far_younger = here & (age - age[member] >= PARENT_AGE_GAP)
        younger += far_younger
        younger_children += far_younger & child[member]
        shared_ids = [(a != 0) & (a == b[member]) for a in ids for b in ids]
        siblings += here & child[member] & np.any(shared_ids, axis=0)
    # own_children_in_household also counts grown children, such as the mother
    # who lives with a grandparent. So the count shows a parent of the children
    # only if it covers everybody in the home who is young enough.
    own_children = person("own_children_in_household", year)
    parent_of_all = ~child & (own_children >= max_(younger, max_(children, 1)))
    # One family also has a child who shares a parent with each of the others.
    one_family = home.any(parent_of_all | (child & (siblings == children)))
    linked = linked_child_count(person, year, child) > 0
    parent_unknown = child & ((ids[0] == 0) | (ids[1] == 0) | (ids[0] == ids[1]))
    known, unrelated = dc_tanf_parent_evidence(person, period)
    parent = known | ((parent_of_all | linked) & ~unrelated)
    named = (children > 0) & ~home.any(parent_unknown)
    others_named = unrelated | (named & ~child & ~parent)
    return younger_children > 0, parent, others_named, one_family


def dc_tanf_early_cut(person, period, parameters, members):
    """Test the proposed unit without reading final membership or income."""
    home = person.spm_unit
    p = parameters(period).gov.states.dc.dhs.tanf
    table = p.standard_payment
    work = p.work_requirement
    year = period.this_year
    child = person("dc_pap_eligible_child", period)
    gac = person("dc_gac_eligible_child", period)
    related = child & ~gac
    ssi = dc_tanf_receives_ssi(person, period)
    adult = person("is_tax_unit_head_or_spouse", period)
    earned, other, support = dc_tanf_person_income(person, period, parameters)
    income = earned + other
    filer = (
        members
        & adult
        & ~ssi
        & ~person.tax_unit.any(child)
        & person("dc_tanf_is_possible_relative", period)
        & ~person("is_pregnant", year)
        & (income <= 0)
    )
    old_enough, parent, others_named, _ = dc_tanf_parent_entries(
        person, period, related
    )
    possible_second = (
        home.any(parent & ssi)
        & ~home.any(parent & ~ssi)
        & home.any(filer & old_enough & ~others_named)
    )
    unresolved = home.any(filer) & (
        home.any(members & ssi) | home.any(filer & ~old_enough)
    )
    age = person("age_in_month", period)
    youngest = home.min(where(related, age, np.inf))
    exempt = (age > work.work_exempted.elderly_age_threshold) | person(
        "is_full_time_college_student", period
    )
    hours = person("weekly_hours_worked", year)
    enough = hours >= work.required_hours.single_parent.amount.calc(youngest)
    heads = members & adult
    combined = home.sum(heads * hours) >= work.required_hours.two_parents.amount
    works = where(home.sum(heads) > 1, combined, enough)
    fails = home.any(heads & ~exempt & ~works)
    caregiver = adult & (person.tax_unit.any(related) | parent)
    protected = members & ~ssi & (related | (caregiver & (exempt | enough)))
    size = min_(home.sum(members), table.max_unit_size).astype(int)
    kept = min_(home.sum(protected), table.max_unit_size).astype(int)
    disregard = min_(home.sum(members * support), p.income.deductions.child_support)
    care = home("dc_tanf_childcare_deduction", period)
    counted = max_(home.sum(members * income) - disregard - care, 0)
    rate = dc_tanf_earlier_sanction_rate(parameters, period)
    reduced = max_(table.amount[size] - counted, 0) * (1 - rate)
    # Excluding a student-age dependent after this comparison would
    # make the proposed and final units differ.
    outside = outside_unit_by_student_age(person, period, parameters)
    advance = (
        ~home.any(outside & members)
        & home("is_tanf_enrolled", period)
        & fails
        & home.any(related)
        & ~home.any(~members & ~gac)
        & unresolved
        & ~possible_second
        & ~home.any(age < work.work_exempted.infant_age_threshold)
        & (np.round(reduced, 2) >= table.amount[kept])
    )
    return advance, reduced


class dc_tanf_is_assistance_unit_member(Variable):
    value_type = bool
    entity = Person
    label = "Member of the DC Temporary Assistance for Needy Families (TANF) assistance unit"
    definition_period = MONTH
    reference = (
        "https://code.dccouncil.gov/us/dc/council/code/sections/4-205.15#(e)(1)",
        "https://code.dccouncil.gov/us/dc/council/code/sections/4-205.15#(a)",
        "https://code.dccouncil.gov/us/dc/council/code/sections/4-205.05a#(a)",
        "https://dhs.dc.gov/sites/default/files/dc/sites/dhs/page_content/attachments/ESA_Policy_Manual_Combined.pdf#page=92",
        "https://dhs.dc.gov/sites/default/files/dc/sites/dhs/page_content/attachments/ESA_Policy_Manual_Combined.pdf#page=101",
    )
    defined_for = StateCode.DC

    def formula(person, period, parameters):
        p = parameters(period).gov.states.dc.dhs.tanf
        limits = parameters(period).gov.usda.snap.asset_test.limit
        year = period.this_year
        # D.C. Code 4-205.15(e)(1) excludes "an individual who receives SSI
        # benefits", a parent or a child.
        receives_ssi = dc_tanf_receives_ssi(person, period)
        # General Assistance for Children has an assistance unit of its own.
        gac_child = person("dc_gac_eligible_child", period)
        if period.start.year < FIRST_MODELED_YEAR:
            # The limit for savings starts then. Without it the tests below can't
            # be made, and everybody else counts.
            return ~gac_child
        home = person.spm_unit
        child = person("dc_pap_eligible_child", period)
        related_child = child & ~gac_child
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
        is_parent = (
            person("is_parent", year)
            | parent
            | (own_children > 0)
            | (linked_child_count(person, year) > 0)
        )
        counted = home.any(~child & (own_children > 0))
        if has_input_for_period(person.simulation, "is_parent", year):
            counted = counted | home.any(~child & person("is_parent", year))
        no_parent = others_named | (counted & ~is_parent & (own_children == 0))
        stranger = (
            head_or_spouse
            & person.tax_unit.any(gac_child)
            & ~claims
            & ~receives_ssi
            & no_parent
            & home.any(receives_ssi & (claims | parent))
        )

        # Compare grants only when the entries still leave a relative's
        # relationship to the TANF children open.
        unknown = person("dc_tanf_is_possible_relative", period) & ~stranger
        unknown_adult = home.any(unknown & ~receives_ssi)
        # Until that is entered, people on SSI stay in the unit if the income of
        # either one, or the hours of the person on SSI, can change the grant.
        # Otherwise a relative's wages would count against a smaller payment.
        earned, other, monthly_support = dc_tanf_person_income(
            person, period, parameters
        )
        income = earned + other
        hours = person("weekly_hours_worked", year)
        matters = (receives_ssi & ((income > 0) | (hours > 0))) | (
            unknown & (income > 0)
        )
        # The same goes for child support above the disregard, if some of it is
        # from a person on SSI who may be no parent of the children at home.
        support = monthly_support * 12 * ~stranger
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
        outside = receives_ssi | gac_child | stranger
        savings = home.sum(accounts * ~outside)
        over_limit = np.round(savings, 2) > limits.standard
        savings_unknown = home.any(unknown & ~outside & (accounts > 0)) & over_limit
        # A pooled total can hide an SSI recipient's savings. Keep the
        # higher limit until their accounts are listed or the rest fits.
        elderly_age = parameters(period).gov.usda.elderly_age_threshold
        higher_limit = (person("age_in_month", period) >= elderly_age) | person(
            "is_disabled", period
        )
        pooled_unknown = np.zeros(person.count, dtype=bool)
        if has_input_for_period(person.simulation, "spm_unit_cash_assets", year):
            total = home("spm_unit_cash_assets", year).astype(np.float64)
            rest = np.round(np.round(total, 2) - home.sum(accounts * outside), 2)
            pooled_unknown = (
                home.any(receives_ssi & higher_limit & ~gac_child)
                & ~home.any(higher_limit & ~outside)
                & home.any(receives_ssi & ~gac_child & (accounts == 0))
                & (rest > limits.standard)
            )
            savings = where(total > 0, rest, savings)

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
            infant_exempt = ~joint & home.any(infant & (~gac_child | ~enrolled))
            required = work.required_hours
            youngest = home.min(where(gac_child & enrolled, np.inf, age))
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
        savings_of_ssi = accounts * (receives_ssi & ~gac_child)
        limit_of_all = where(
            home.any(higher_limit & ~gac_child),
            limits.elderly_disabled,
            limits.standard,
        )
        savings_of_all = np.round(savings + home.sum(savings_of_ssi), 2)
        all_over_limit = savings_of_all > limit_of_all
        # Compare with the grant if the possible relative were left out.
        # Keep the smaller unit on ties and when it already pays nothing.
        smaller = ~outside
        larger = ~gac_child
        without_relative = smaller & ~unknown
        regular = work.sanction.rate
        small_grant = grant(smaller, savings, regular)
        large_grant = grant(larger, savings_of_all, regular)
        target = grant(
            without_relative,
            savings - home.sum(accounts * (unknown & smaller)),
            regular,
        )
        claims_other = unknown & head_or_spouse & person.tax_unit.any(gac_child)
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
        cut_applies, sanctioned_grant = dc_tanf_early_cut(
            person, period, parameters, larger
        )
        sanction_unknown = (
            cut_applies
            & ~all_over_limit
            & ~over_limit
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
        # Complete evidence excludes separate filers. When the child's
        # parent gets SSI, the stepparent also stays out (§§ 4-205.15(a)(1A),
        # 4-205.22(b)(1A)(C)). Preserve the combined pregnancy grant.
        known, unrelated = dc_tanf_parent_evidence(person, period)
        separate = ~claims | home.any(known & receives_ssi)
        excluded = unrelated & head_or_spouse & separate & ~pregnant
        settled = home.any(known) & ~home.any(pregnant)
        fallback = (~receives_ssi & ~stranger) | unsettled
        return (
            where(settled, ~receives_ssi & ~excluded, fallback) & ~gac_child & ~outside
        )
