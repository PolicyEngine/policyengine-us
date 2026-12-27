from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    group_member_indices,
    tax_unit_parent_indices,
)


class ct_ui_dependent_allowance(Variable):
    documentation = """
    Connecticut UI weekly dependency allowance under Conn. Gen. Stat.
    § 31-234: $15 a week for a nonworking spouse living in the same household
    and for each of the claimant's children or stepchildren wholly or mainly
    supported by the claimant who is under 18, under 21 and in full-time
    attendance at a secondary school, technical school, college or state
    accredited job training program, or mentally or physically handicapped.
    Allowances are paid for at most five dependents and may not exceed the
    whole dollars in 100% of the total unemployment benefit rate.

    Children. A three-judge federal court (365 F. Supp. 1164, 1170, D. Conn.
    1973) declared that the word "children" in § 31-234
    "includes those to whom the statute's eligible individual stand in loco
    parentis", and CT DOL's benefits guide tells a claimant who acts "as a
    legal guardian for a child, or act in the place of a mother or father"
    and is that child's whole or main support to submit a Dependency form.
    A child counts when it is a dependent in the claimant's tax unit, is
    under 18, under 21 and a full-time student (is_full_time_student), or
    disabled, and is the claimant's child, stepchild or a person to whom the
    claimant stands in loco parentis.
    ct_ui_in_loco_parentis_claimant_id covers the last: when it names the
    head or spouse, only that person counts the child, whatever the child's
    parent ids name; an id that names neither credits no one and leaves the
    child to its parent ids. Otherwise parent_1_id and parent_2_id decide:
    they name natural, adoptive and step parents alike, and 0 means unknown.
    A dependent is a child or stepchild when either id names the head or
    spouse. A dependent whose ids name neither is not treated as a child
    when its two ids name two other parents; when it carries a parent id of
    the head or spouse, which makes it a filer's sibling or half-sibling; or
    when an id names another tax-unit member, such as a filer's child
    (making it the filers' grandchild), a filer's sibling (a niece or
    nephew) or the claimant's dependent partner. Any other dependent, with
    one id or none, is treated as a child when younger than the older of the
    head and spouse and not marked as a parent or grandparent of either
    (is_parent_of_filer_or_spouse, is_grandparent_of_filer_or_spouse). So a
    single mother's child whose only id names the absent father counts, but
    one whose id names a live-in father who is her tax dependent counts only
    when its other id names her. The fallback still counts a younger
    dependent who is not a child, such as a niece, nephew or grandchild, who
    has no ids or whose only id names someone outside the tax unit; supply
    both parent ids, where the dependent has two parents, to exclude it.

    Nonworking spouse. § 31-234 pays the allowance for a "nonworking spouse,
    as defined by regulation". Regs., Conn. State Agencies § 31-222-15
    defines one as "a lawful husband or wife who, at the beginning of the
    individual's benefit year, was living in the same household as the
    individual and who has not been gainfully employed for hire at any time
    during the three-month period preceding the beginning of the benefit
    year, or who has a mental or physical disability that is expected to
    continue for a long or indefinite time or who is pregnant." The model
    uses proxies: the other head or spouse of a married tax unit for the
    lawful spouse living in the same household, zero annual employment
    income for the three-month employment test, and is_disabled for the
    long-term disability. CT DOL's benefits guide also requires the spouse
    to be "unemployed"; the regulation does not, and the model does not
    apply that condition.

    A person receives benefits when monetarily eligible, unemployed for at
    least one week (weeks_unemployed) and owed a payable weekly benefit
    (ct_ui_weekly_payable). When both spouses receive benefits, neither counts
    the other, and only one counts the children: the tax-unit head if the head
    receives benefits, otherwise the spouse. A spouse who is monetarily
    eligible but claims no benefits can still be the claimant's nonworking
    spouse.

    A claimant who fails the § 31-236(a)(8) test for a later benefit year
    (ct_ui_meets_requalifying_test) is not monetarily eligible here, so
    receives no benefits and no allowance. The other spouse, if receiving
    benefits, then counts the couple's children, and counts the claimant who
    failed as a nonworking spouse if the test above is met. But a child whose
    ct_ui_in_loco_parentis_claimant_id names the claimant who failed is counted
    by no one, which is the model's choice.

    Approximations: tax-unit membership stands in for the claimant's support,
    so a child counts only for the head or spouse of the tax unit that claims
    it, and a claimant who supports a child but is a dependent in someone
    else's tax unit gets no child allowance; § 31-234 applies the
    both-spouses rule only to a week in which both receive benefits, but the
    model applies it for the whole year whenever both spouses collect, even
    in different weeks, and gives the children to the head rather than to
    the spouse who is their main support, except a child whose
    ct_ui_in_loco_parentis_claimant_id names the spouse (CT DOL's claimant
    FAQ: "The dependent allowance is awarded to the spouse who is the main,
    or only, support"); and is_disabled stands in for § 31-234's handicapped
    child.
    Household facts are read for the period, not at the start of the benefit
    year.
    """

    value_type = float
    entity = Person
    label = "Connecticut UI weekly dependency allowance"
    unit = USD
    definition_period = YEAR
    defined_for = "ct_ui_monetarily_eligible"
    reference = (
        "https://www.cga.ct.gov/current/pub/chap_567.htm#sec_31-234",
        "https://www.cga.ct.gov/current/pub/chap_567.htm#sec_31-236",
        "https://web.archive.org/web/20241110022841/https://law.justia.com/cases/federal/district-courts/FSupp/365/1164/1414386/",
        "https://eregulations.ct.gov/eRegsPortal/Browse/getDocument?guid=%7B99EC8E8A-0D2B-4A9D-80F1-D6A758B50077%7D#page=1",
        "https://portal.ct.gov/dolui/benefits-booklet/benefits-booklet---a-guide-to-collecting-benefits-in-connecticut",
        "https://portal.ct.gov/DOLUI/reemployct-claimantfaqs",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.ct.dol.unemployment_insurance.dependents
        tax_unit = person.tax_unit
        monetarily_eligible = person("ct_ui_monetarily_eligible", period)
        is_head = person("is_tax_unit_head", period)
        is_spouse = person("is_tax_unit_spouse", period)
        head_or_spouse = is_head | is_spouse
        disabled = person("is_disabled", period)
        age = person("age", period)

        # § 31-234 counts the claimant's "children or stepchildren", and
        # Vaccarella v. Fusari reads "children" to include those to whom the
        # claimant stands in loco parentis, whatever their parent ids name.
        in_loco_parentis_id = person("ct_ui_in_loco_parentis_claimant_id", period)
        person_id = person("person_id", period)
        # Parent ids name natural, adoptive and step parents, and 0 means
        # unknown, so an id that names the head or spouse marks a child or
        # stepchild of the couple.
        first, second = tax_unit_parent_indices(person, period)
        names_filer = np.where(first >= 0, head_or_spouse[first], False) | np.where(
            second >= 0, head_or_spouse[second], False
        )
        # Two different ids that name neither filer identify both parents. A
        # second id that repeats the first names no second parent.
        parent_1 = person("parent_1_id", period)
        parent_2 = person("parent_2_id", period)
        both_parents_known = (parent_1 != 0) & (parent_2 != 0) & (parent_1 != parent_2)
        # A dependent who carries a parent id of the head or spouse shares
        # that parent, wherever the parent lives, so is a filer's sibling or
        # half-sibling.
        shares_filer_parent = np.zeros(person.count, dtype=bool)
        for member in group_member_indices(tax_unit):
            safe = np.maximum(member, 0)
            filer = (member >= 0) & head_or_spouse[safe]
            for own_id in (parent_1, parent_2):
                shares_filer_parent |= (
                    filer
                    & (own_id != 0)
                    & ((own_id == parent_1[safe]) | (own_id == parent_2[safe]))
                )
        # An id that names a tax-unit member other than the head or spouse
        # places the dependent's parent in the unit: a filer's child makes it
        # the filers' grandchild, a filer's sibling a niece or nephew. Such a
        # dependent is not inferred to be a filer's child; it counts only
        # through an id that names the head or spouse, or a designation.
        names_nonfiler_member = np.where(
            first >= 0, ~head_or_spouse[first], False
        ) | np.where(second >= 0, ~head_or_spouse[second], False)
        # With one id or none, no parent shared with a filer and no parent who
        # is another tax-unit member, a dependent younger than the older filer
        # and not marked as a filer's parent or grandparent stands in for a
        # child.
        filer_age = tax_unit.max(where(head_or_spouse, age, 0))
        unlinked_child = (
            ~both_parents_known
            & ~shares_filer_parent
            & ~names_nonfiler_member
            & (age < filer_age)
            & ~person("is_parent_of_filer_or_spouse", period)
            & ~person("is_grandparent_of_filer_or_spouse", period)
        )
        is_dependent = person("is_tax_unit_dependent", period)
        student = person("is_full_time_student", period)
        age_eligible = (
            (age < p.age_limit.child)
            | ((age < p.age_limit.student) & student)
            | disabled
        )
        # A designation that names the head or spouse takes the child out of
        # the shared count and, if the child qualifies, credits it to that
        # person alone, so the other spouse never counts it. A designation
        # that names anyone else credits no one and leaves the child to the
        # parent ids.
        designation_names_filer = np.zeros(person.count, dtype=bool)
        designated_children = np.zeros(person.count, dtype=int)
        for member in group_member_indices(tax_unit):
            safe = np.maximum(member, 0)
            valid_designation = (
                (member >= 0)
                & is_dependent[safe]
                & age_eligible[safe]
                & (in_loco_parentis_id[safe] == person_id)
                & head_or_spouse
            )
            designated_children += valid_designation
            designation_names_filer |= (
                (member >= 0)
                & (in_loco_parentis_id == person_id[safe])
                & head_or_spouse[safe]
            )
        claimant_child = (
            is_dependent & (names_filer | unlinked_child) & ~designation_names_filer
        )
        qualifying_children = tax_unit.sum(claimant_child & age_eligible)
        # § 31-234 keys the both-spouses rule to receiving benefits, not to
        # monetary eligibility: a person receives benefits when eligible,
        # unemployed for at least one week and owed a payable weekly benefit.
        weeks_unemployed = person("weeks_unemployed", period)
        weekly_payable = person("ct_ui_weekly_payable", period)
        receives_benefits = (
            monetarily_eligible & (weeks_unemployed > 0) & (weekly_payable > 0)
        )
        # Only one spouse receives the allowance for the children: the head
        # if the head receives benefits, otherwise the spouse.
        head_receives_benefits = tax_unit.sum(is_head & receives_benefits) > 0
        counts_children = is_head | (is_spouse & ~head_receives_benefits)
        children = where(counts_children, qualifying_children, 0) + designated_children

        # Nonworking spouse. A spouse who also receives benefits does not
        # count; a monetarily eligible spouse who claims nothing can.
        # Candidate: us-ct:ui-nonworking-spouse-unemployed
        employment_income = person("employment_income", period)
        pregnant = person("is_pregnant", period)
        nonworking = (employment_income <= 0) | disabled | pregnant
        spouse_candidate = head_or_spouse & nonworking & ~receives_benefits
        partner_candidates = tax_unit.sum(spouse_candidate) - spouse_candidate
        married = tax_unit("tax_unit_married", period)
        has_dependent_spouse = married & head_or_spouse & (partner_candidates > 0)

        dependents = min_(children + has_dependent_spouse, p.max_dependents)
        allowance = dependents * p.amount
        weekly_benefit_amount = person("ct_ui_weekly_benefit_amount", period)
        allowance_cap = np.floor(p.max_share_of_wba * weekly_benefit_amount)
        return min_(allowance, allowance_cap)
