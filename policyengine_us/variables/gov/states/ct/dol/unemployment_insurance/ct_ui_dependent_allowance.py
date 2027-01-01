from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    group_member_indices,
)
from policyengine_us.variables.gov.states._ui_dependent_allowance import (
    filers,
)
from policyengine_us.variables.gov.states.ct.dol.unemployment_insurance.ct_ui_shared_children import (
    child_age_eligible,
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
    uses the two filers in a marital unit who share a household, even on
    separate returns. Dependents do not count. With more filers, only a
    head and spouse on the same return identify a pair. A qualifying spouse
    adds $390 over 26 weeks at $15 before caps. The model uses zero annual
    employment income for the three-month employment test and is_disabled for the
    long-term disability. CT DOL's benefits guide also requires the spouse
    to be "unemployed"; the regulation does not, and the model does not
    apply that condition.
    When both spouses receive benefits, a disabled or pregnant one still counts
    in the weeks in which only the other is paid (ct_ui). One who qualifies only
    by zero employment income does not: a person who collects benefits has
    worked, and no input says whether that work ended more than three months
    before the claimant's benefit year.

    A person receives benefits when monetarily eligible, unemployed for at
    least one week (weeks_unemployed) and owed a payable weekly benefit
    (ct_ui_weekly_payable). When both spouses receive benefits, this weekly
    amount counts neither for the other and gives shared children to the head.
    The annual benefit adds the allowances for weeks in which only one of them
    is paid. The second filer can claim shared children in those weeks only
    if the filers share a marital unit or at least one dependent's parent IDs
    leave open that the second filer is a parent. Unmarried filers should
    enter separate marital units and both parent IDs for each child.
    A spouse who is monetarily
    eligible but claims no benefits can still be the claimant's nonworking
    spouse.

    A claimant who fails the § 31-236(a)(8) test for a later benefit year
    (ct_ui_meets_requalifying_test) is not monetarily eligible here, so
    receives no benefits and no allowance. The other spouse, if receiving
    benefits, then counts the couple's children, and counts the claimant who
    failed as a nonworking spouse if the test above is met. But a child whose
    ct_ui_in_loco_parentis_claimant_id names the claimant who failed is counted
    by no one, which is the model's choice.

    For shared and designated children the model reads "mainly" as more
    than half. The statute leaves a largest contribution below a majority
    unresolved. A positive current share takes priority. Otherwise the
    latest year with positive costs or a positive payment still counts,
    even if it is an earlier year. With positive costs, an entered zero
    excludes the child. A blank payment or missing costs leave tax-unit
    dependency as the proxy for support. Update both amounts when support
    changes.
    Only the head or spouse of the tax unit
    claiming the child can count it, so a claimant who is a dependent in
    someone else's tax unit gets no child allowance. § 31-234 applies the
    both-spouses rule weekly. The model takes the claims to start together
    unless both filers enter unemployment_insurance_benefit_year_start_day,
    and assigns shared children during overlap to the head instead of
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
        qualifying_children = person("ct_ui_shared_children", period)
        age_eligible = child_age_eligible(person, period, p)
        is_dependent = person("is_tax_unit_dependent", period)
        in_loco_parentis_id = person("ct_ui_in_loco_parentis_claimant_id", period)
        person_id = person("person_id", period)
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
        # § 31-234 keys the both-spouses rule to receiving benefits, not to
        # monetary eligibility: a person receives benefits when eligible,
        # unemployed for at least one week and owed a payable weekly benefit.
        weeks_unemployed = person("weeks_unemployed", period)
        weekly_payable = person("ct_ui_weekly_payable", period)
        receives_benefits = (
            monetarily_eligible & (weeks_unemployed > 0) & (weekly_payable > 0)
        )
        # Initial weekly allocation. ct_ui handles later weeks.
        head_receives_benefits = tax_unit.sum(is_head & receives_benefits) > 0
        counts_children = is_head | (is_spouse & ~head_receives_benefits)
        children = where(counts_children, qualifying_children, 0) + designated_children

        # Nonworking spouse. A spouse who also receives benefits does not
        # count; a monetarily eligible spouse who claims nothing can.
        # Candidate: us-ct:ui-nonworking-spouse-unemployed
        employment_income = person("employment_income", period)
        pregnant = person("is_pregnant", period)
        nonworking = (employment_income <= 0) | disabled | pregnant
        partner = spouse_index(person, period)
        has_dependent_spouse = (partner >= 0) & (nonworking & ~receives_benefits)[
            partner
        ]

        return capped_allowance(
            person, period, p, (children + has_dependent_spouse) * p.amount
        )


def spouse_index(person, period):
    """Index of the co-resident spouse, or -1 without an identifiable pair."""
    filer = filers(person, period) & ~person("is_tax_unit_dependent", period)
    household = person.household.reference_entity.members_entity_id
    tax_unit = person.tax_unit.reference_entity.members_entity_id
    head = person("is_tax_unit_head", period)
    rows = np.arange(person.count)
    pair = person.marital_unit.sum(filer) == 2
    two_on_return = person.tax_unit.sum(filer) == 2
    partner = np.full(person.count, -1, dtype=int)
    for member in group_member_indices(person.marital_unit):
        other = (
            (member >= 0)
            & (member != rows)
            & filer
            & filer[member]
            & (household == household[member])
        )
        joint = two_on_return & (tax_unit == tax_unit[member]) & (head != head[member])
        partner = where(other & (pair | joint), member, partner)
    return partner


def capped_allowance(person, period, p, allowance):
    weekly_benefit_amount = person("ct_ui_weekly_benefit_amount", period)
    allowance_cap = np.floor(p.max_share_of_wba * weekly_benefit_amount)
    return min_(min_(allowance, p.max_dependents * p.amount), allowance_cap)
