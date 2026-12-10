from policyengine_us.model_api import *


class ct_ui_dependent_allowance(Variable):
    """Connecticut UI weekly dependency allowance under Conn. Gen. Stat.
    § 31-234: $15 a week for a nonworking spouse living in the same household
    and for each child or stepchild wholly or mainly supported by the claimant
    who is under 18, under 21 and in full-time attendance at a secondary
    school, technical school, college or state accredited job training
    program, or mentally or physically handicapped. Allowances are paid for
    at most five dependents and may not exceed the whole dollars in 100% of
    the total unemployment benefit rate.

    Dependents come from household structure. A qualifying child is any
    dependent in the claimant's tax unit (the proxy for "wholly or mainly
    supported") who is under 18, under 21 and a full-time student
    (is_full_time_student), or disabled. The model does not check that the
    dependent is the claimant's child or stepchild, or a child in the
    claimant's legal guardianship or care, which CT DOL's benefits guide also
    accepts, so it also counts other tax-unit dependents who meet those tests,
    such as a disabled parent or adult sibling. A nonworking spouse, defined
    in Regs., Conn. State Agencies § 31-222-15, is the other head or spouse of
    a married tax unit who is pregnant, is disabled, or had no employment
    income; zero annual employment income stands in for "not gainfully
    employed for hire" in the three months before the benefit year. The
    regulation lists the three conditions as alternatives, so a working
    spouse who is pregnant or disabled counts. CT DOL's benefits guide also
    requires the spouse to be unemployed at the start of the benefit year
    ("your spouse is unemployed, lives in the same household with you and
    either has not worked during the past three months or is pregnant or has
    a mental or physical disability"); the model follows the regulation,
    which § 31-234 incorporates ("nonworking spouse, as defined by
    regulation"), and does not apply that extra condition.

    A person receives benefits when monetarily eligible, unemployed for at
    least one week (weeks_unemployed) and owed a payable weekly benefit
    (ct_ui_weekly_payable). When both spouses receive benefits, neither counts
    the other, and only one counts the children: the tax-unit head if the head
    receives benefits, otherwise the spouse. Benefits are annual, so two
    spouses who both claim are treated as claiming in the same weeks. A
    spouse who is monetarily eligible but claims no benefits can still be the
    claimant's nonworking spouse.
    """

    value_type = float
    entity = Person
    label = "Connecticut UI weekly dependency allowance"
    unit = USD
    definition_period = YEAR
    defined_for = "ct_ui_monetarily_eligible"
    reference = (
        "https://www.cga.ct.gov/current/pub/chap_567.htm#sec_31-234",
        "https://www.law.cornell.edu/regulations/connecticut/Regs-Conn-State-Agencies-SS-31-222-15",
        "https://portal.ct.gov/dolui/benefits-booklet/benefits-booklet---a-guide-to-collecting-benefits-in-connecticut",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.ct.dol.unemployment_insurance.dependents
        tax_unit = person.tax_unit
        monetarily_eligible = person("ct_ui_monetarily_eligible", period)
        is_head = person("is_tax_unit_head", period)
        is_spouse = person("is_tax_unit_spouse", period)
        head_or_spouse = is_head | is_spouse
        disabled = person("is_disabled", period)

        # Qualifying children and stepchildren.
        age = person("age", period)
        student = person("is_full_time_student", period)
        is_dependent = person("is_tax_unit_dependent", period)
        qualifying_child = is_dependent & (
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
