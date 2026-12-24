from policyengine_us.model_api import *


class md_ui_dependent_allowance(Variable):
    documentation = """
    Weekly allowance for supported children under age 16 under § 8-804.

    Use tax-unit dependents and their reported ages as a proxy for supported
    children at the start of the benefit year. When a head and spouse both
    claim and are both monetarily eligible, assign the children to the head.
    Claim order, benefit-year ages, and reassignment between claimants are
    outside the annual model.

    A parent who is not monetarily eligible, for example for failing the
    § 8-910 test for a later benefit year, gets no allowance, and the children
    go to the other parent if that parent claims and is eligible. For a parent
    who fails only § 8-910, that is the model's choice. Section 8-804(b)(1)
    bars the allowance "for any week in which an unemployment benefit is not
    payable to the claimant", but § 8-804(c)(2) says that a child determined
    to be a claimant's dependent "may not be considered to be a dependent of
    any other claimant whose benefit year starts within 1 year after the
    determination". The law does not settle whether that holds the child to a
    parent whose claim cannot be paid.
    """

    value_type = float
    entity = Person
    label = "Maryland unemployment insurance weekly dependent allowance"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://mgaleg.maryland.gov/2026RS/Statute_Web/gle/8-804.pdf#page=1",
        "https://mgaleg.maryland.gov/2026RS/Statute_Web/gle/8-910.pdf#page=1",
        "https://labor.maryland.gov/employment/clmtguide/uiclmtpamphlet.pdf#page=17",
    )
    defined_for = StateCode.MD

    def formula(person, period, parameters):
        p = parameters(period).gov.states.md.labor.unemployment_insurance
        tax_unit = person.tax_unit
        is_dependent = tax_unit.members("is_tax_unit_dependent", period)
        age = tax_unit.members("age", period)
        count = tax_unit.sum(is_dependent & (age < p.dependents.child_age_limit))
        allowance = (
            min_(count, p.dependents.max_children) * p.dependents.amount_per_child
        )

        weekly_benefit = person("md_ui_weekly_benefit_amount", period)
        is_head = person("is_tax_unit_head", period)
        is_spouse = person("is_tax_unit_spouse", period)
        qualifies = person("md_ui_monetarily_eligible", period)
        claims = qualifies & (person("weeks_unemployed", period) > 0)
        head_claims = tax_unit.any(is_head & claims)
        spouse_claims = tax_unit.any(is_spouse & claims)
        receives_allowance = (is_head & qualifies & (claims | ~spouse_claims)) | (
            is_spouse & claims & ~head_claims
        )

        # § 8-804(b)(2) caps the combined basic benefit and allowance.
        room_under_cap = max_(p.wba.max_amount - weekly_benefit, 0)
        return where(receives_allowance, min_(allowance, room_under_cap), 0)
