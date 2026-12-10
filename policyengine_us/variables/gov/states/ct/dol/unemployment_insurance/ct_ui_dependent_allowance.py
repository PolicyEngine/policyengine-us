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

    Dependents come from household structure. A qualifying child is a
    dependent in the claimant's tax unit (the proxy for "wholly or mainly
    supported") who is under 18, under 21 and a full-time student
    (is_full_time_student), or disabled. A nonworking spouse, defined in
    Regs., Conn. State Agencies § 31-222-15, is the other head or spouse of a
    married tax unit who is pregnant, is disabled, or had no employment
    income; zero annual employment income stands in for "not gainfully
    employed for hire" in the three months before the benefit year. When both
    spouses receive benefits, neither counts the other, and only one counts
    the children: the tax-unit head if the head is monetarily eligible,
    otherwise the spouse.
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
        # Only one spouse receives the allowance for the children.
        head_is_eligible = tax_unit.sum(is_head & monetarily_eligible) > 0
        counts_children = is_head | (is_spouse & ~head_is_eligible)
        children = where(counts_children, qualifying_children, 0)

        # Nonworking spouse. A spouse who also receives benefits does not
        # count, so a monetarily eligible spouse is excluded.
        employment_income = person("employment_income", period)
        pregnant = person("is_pregnant", period)
        nonworking = (employment_income <= 0) | disabled | pregnant
        spouse_candidate = head_or_spouse & nonworking & ~monetarily_eligible
        partner_candidates = tax_unit.sum(spouse_candidate) - spouse_candidate
        married = tax_unit("tax_unit_married", period)
        has_dependent_spouse = married & head_or_spouse & (partner_candidates > 0)

        dependents = min_(children + has_dependent_spouse, p.max_dependents)
        allowance = dependents * p.amount
        weekly_benefit_amount = person("ct_ui_weekly_benefit_amount", period)
        allowance_cap = np.floor(p.max_share_of_wba * weekly_benefit_amount)
        return min_(allowance, allowance_cap)
