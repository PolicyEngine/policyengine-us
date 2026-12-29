from policyengine_us.model_api import *
from policyengine_us.tools.general import has_input_for_period
from policyengine_us.tools.parameters import FIRST_MODELED_YEAR
from policyengine_us.variables.gov.states.dc.dhs.gac.dc_gac_countable_resources import (
    dc_cash_assets,
)
from policyengine_us.variables.gov.states.dc.dhs.tanf.income.dc_tanf_excluded_student_age_dependent import (
    outside_unit_by_student_age,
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
    parent_unknown = child & ((ids[0] == 0) | (ids[1] == 0))
    parent = parent_of_all | linked
    named = (children > 0) & ~home.any(parent_unknown)
    others_named = named & ~child & ~parent
    return younger_children > 0, parent, others_named, one_family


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
        # D.C. Code 4-205.15(e)(1) excludes "an individual who receives SSI
        # benefits", a parent or a child. Reported receipt counts too, because
        # the model can work out $0 for someone who gets SSI.
        receives_ssi = (person("ssi", period) > 0) | person("receives_ssi", period)
        # General Assistance for Children has an assistance unit of its own.
        gac_child = person("dc_gac_eligible_child", period)
        if period.start.year < FIRST_MODELED_YEAR:
            # The limit for savings starts then. Without it the tests below can't
            # be made, and everybody else counts.
            return ~gac_child
        # A parent is in the unit. A grown child or another relative isn't, but the
        # model counts them. For somebody without a child on their own tax return,
        # only own_children_in_household or a parent id tells which.
        home = person.spm_unit
        child = person("dc_pap_eligible_child", period)
        related_child = child & ~gac_child
        old_enough, parent, others_named, one_family = dc_tanf_parent_entries(
            person, period, related_child
        )
        head_or_spouse = person("is_tax_unit_head_or_spouse", period)
        caretaker = head_or_spouse & person.tax_unit.any(child)
        unknown = ~child & ~caretaker & ~parent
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
        hours = person("weekly_hours_worked", period.this_year)
        matters = (receives_ssi & ((income > 0) | (hours > 0))) | (
            unknown & (income > 0)
        )
        # The same goes for child support above the disregard, if some of it is
        # from a person on SSI who may be no parent of the children at home.
        p = parameters(period).gov.states.dc.dhs.tanf.income.deductions
        support = person("child_support_received", period.this_year).astype(np.float64)
        above_disregard = np.round(home.sum(support) / 12, 2) > p.child_support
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
        savings = accounts * ~receives_ssi * ~gac_child
        usda = parameters(period).gov.usda
        limit = usda.snap.asset_test.limit.standard
        over_limit = np.round(home.sum(savings), 2) > limit
        savings_unknown = home.any(unknown & (savings > 0)) & over_limit
        # A pooled total can hide an SSI recipient's savings. Keep the
        # higher limit until their accounts are listed or the rest fits.
        year = period.this_year
        if has_input_for_period(person.simulation, "spm_unit_cash_assets", year):
            total = home("spm_unit_cash_assets", year).astype(np.float64)
            listed = home.sum(accounts * (receives_ssi | gac_child))
            rest = np.round(np.round(total, 2) - listed, 2)
            higher_limit = (
                person("age_in_month", period) >= usda.elderly_age_threshold
            ) | person("is_disabled", period)
            savings_unknown |= (
                home.any(receives_ssi & higher_limit & ~gac_child)
                & ~home.any(higher_limit & ~receives_ssi & ~gac_child)
                & home.any(receives_ssi & ~gac_child & (accounts == 0))
                & (rest > limit)
            )
        # A relative who claims a child is in the unit only on request (4-205.15(d)).
        # Only two parent ids that name other people show such a relative.
        claims = head_or_spouse & person.tax_unit.any(related_child)
        relative = claims & others_named & ~receives_ssi
        # Two families in one home are two units (4-205.15(a)). The model pays them
        # as one, so a smaller size would pay them even less. That may be so if the
        # children are on two tax returns, if another adult who could be a parent
        # lives with two or more children, if parent entries don't make the children
        # one family, or if the other adult is pregnant.
        other_adult = ~child & ~claims
        returns = home.sum(claims & person("is_tax_unit_head", period))
        with_ids = related_child & has_parent_ids(person, year)
        entered = person("is_parent", year) | with_ids
        several = (home.sum(related_child) > 1) & (
            (returns > 1) | home.any((other_adult & old_enough) | entered)
        )
        pregnant = person("is_pregnant", year) & other_adult & ~parent & ~receives_ssi
        two_families = (several & ~one_family) | home.any(pregnant)
        unsettled = home.any(child) & (
            (home.any(unknown & ~receives_ssi) & home.any(matters))
            | support_unknown
            | savings_unknown
            | home.any(relative)
            | two_families
        )
        # At 18 only a full-time secondary student is a qualifying sibling.
        outside = outside_unit_by_student_age(person, period, parameters)
        return (~receives_ssi | unsettled) & ~gac_child & ~outside
