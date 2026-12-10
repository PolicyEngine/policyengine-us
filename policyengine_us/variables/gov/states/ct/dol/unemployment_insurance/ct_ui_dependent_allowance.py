from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    has_parent_ids,
    tax_unit_parent_indices,
)


class ct_ui_dependent_allowance(Variable):
    """Connecticut UI weekly dependency allowance under Conn. Gen. Stat.
    § 31-234: $15 a week for a nonworking spouse living in the same household
    and for each of the claimant's children or stepchildren wholly or mainly
    supported by the claimant who is under 18, under 21 and in full-time
    attendance at a secondary school, technical school, college or state
    accredited job training program, or mentally or physically handicapped.
    Allowances are paid for at most five dependents and may not exceed the
    whole dollars in 100% of the total unemployment benefit rate.

    Children and stepchildren. A child counts when it is a dependent in the
    claimant's tax unit, is the child or stepchild of the tax-unit head or
    spouse, and is under 18, under 21 and a full-time student
    (is_full_time_student), or disabled. parent_1_id and parent_2_id name
    natural, adoptive and step parents alike, so a dependent whose ids name
    the head or spouse is a child or stepchild of the couple, and a dependent
    whose ids name anyone else, such as the claimant's disabled sibling,
    does not count. A dependent without parent ids counts when younger than
    the older of the head and spouse and not marked as a parent or
    grandparent of either (is_parent_of_filer_or_spouse,
    is_grandparent_of_filer_or_spouse), which excludes a disabled parent or
    grandparent; without ids, a younger dependent sibling, grandchild, niece
    or nephew still counts, so supply parent ids to exclude them. CT DOL's
    benefits guide also accepts a child for whom the claimant acts as legal
    guardian or in place of a parent; with parent ids the model follows
    § 31-234's "children or stepchildren" and does not count such a child.

    A nonworking spouse, defined in Regs., Conn. State Agencies § 31-222-15,
    is the other head or spouse of a married tax unit who is pregnant, is
    disabled, or had no employment income. The regulation lists the three
    conditions as alternatives, so a working spouse who is pregnant or
    disabled counts. CT DOL's benefits guide also requires the spouse to be
    unemployed at the start of the benefit year ("your spouse is unemployed,
    lives in the same household with you and either has not worked during
    the past three months or is pregnant or has a mental or physical
    disability"); the model follows the regulation, which § 31-234
    incorporates ("nonworking spouse, as defined by regulation"), and does
    not apply that extra condition.

    A person receives benefits when monetarily eligible, unemployed for at
    least one week (weeks_unemployed) and owed a payable weekly benefit
    (ct_ui_weekly_payable). When both spouses receive benefits, neither counts
    the other, and only one counts the children: the tax-unit head if the head
    receives benefits, otherwise the spouse. A spouse who is monetarily
    eligible but claims no benefits can still be the claimant's nonworking
    spouse.

    Approximations: tax-unit membership stands in for the claimant's support,
    so a child counts only for the head or spouse of the tax unit that claims
    it, and a claimant who supports a child but is a dependent in someone
    else's tax unit gets no child allowance; § 31-234 applies the
    both-spouses rule only to a week in which both receive benefits, but the
    model applies it for the whole year whenever both spouses collect, even
    in different weeks, and gives the children to the head rather than to
    the spouse who is their main support (CT DOL's claimant FAQ: "The
    dependent allowance is awarded to the spouse who is the main, or only,
    support"); zero annual employment income stands in for "not been
    gainfully employed for hire at any time during the three-month period
    preceding the beginning of the benefit year"; and is_disabled stands in
    for § 31-222-15's disability "expected to continue for a long or
    indefinite time" and for § 31-234's handicapped child. Household facts
    are read for the period, not at the start of the benefit year.
    """

    value_type = float
    entity = Person
    label = "Connecticut UI weekly dependency allowance"
    unit = USD
    definition_period = YEAR
    defined_for = "ct_ui_monetarily_eligible"
    reference = (
        "https://www.cga.ct.gov/current/pub/chap_567.htm#sec_31-234",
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

        # § 31-234 counts the claimant's "children or stepchildren". Parent
        # ids name natural, adoptive and step parents, so ids that name the
        # head or spouse mark a child or stepchild of the couple.
        # Candidate: us-ct:ui-dependency-allowance-child-in-parents-place
        first, second = tax_unit_parent_indices(person, period)
        names_filer = np.where(first >= 0, head_or_spouse[first], False) | np.where(
            second >= 0, head_or_spouse[second], False
        )
        # Without ids, a dependent younger than the older filer and not marked
        # as a filer's parent or grandparent stands in for a child.
        filer_age = tax_unit.max(where(head_or_spouse, age, 0))
        unlinked_child = (
            ~has_parent_ids(person, period)
            & (age < filer_age)
            & ~person("is_parent_of_filer_or_spouse", period)
            & ~person("is_grandparent_of_filer_or_spouse", period)
        )
        is_dependent = person("is_tax_unit_dependent", period)
        child_or_stepchild = is_dependent & (names_filer | unlinked_child)
        student = person("is_full_time_student", period)
        qualifying_child = child_or_stepchild & (
            (age < p.age_limit.child)
            | ((age < p.age_limit.student) & student)
            | disabled
        )
        qualifying_children = tax_unit.sum(qualifying_child)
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
        children = where(counts_children, qualifying_children, 0)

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
