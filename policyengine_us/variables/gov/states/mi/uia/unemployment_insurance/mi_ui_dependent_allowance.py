from policyengine_us.model_api import *


class mi_ui_dependent_allowance(Variable):
    value_type = float
    entity = Person
    label = "Michigan UI weekly dependent allowance"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://www.legislature.mi.gov/Laws/MCL?objectName=MCL-421-27",
        "https://www.michigan.gov/leo/bureaus-agencies/uia/tools/fact-sheets/what-is-a-dependent",
    )
    defined_for = StateCode.MI

    def formula_2026(person, period, parameters):
        # § 27(b)(4): dependency requires support from the claimant.
        # Approximate qualifying children and parents with tax-unit dependents;
        # use permanent and total disability as an inability-to-work proxy.
        # Precise kinship, support shares and the 90-day support history are
        # not available from annual household structure.
        p = parameters(period).gov.states.mi.uia.unemployment_insurance.dependents
        tax_unit = person.tax_unit
        age = tax_unit.members("age", period)
        student = tax_unit.members("is_full_time_student", period)
        disabled = tax_unit.members("is_permanently_and_totally_disabled", period)
        is_dep = tax_unit.members("is_tax_unit_dependent", period)
        # § 27(b)(4)(c) covers parents separately. A grandparent cannot
        # qualify through the child provision in § 27(b)(4)(a).
        ancestor = tax_unit.members(
            "is_parent_or_grandparent_of_filer_or_spouse", period
        )
        parent = ancestor & ~tax_unit.members(
            "is_grandparent_of_filer_or_spouse", period
        )
        related = tax_unit.members("is_related_to_head_or_spouse", period)
        qualifies_as_child = (
            related
            & ~ancestor
            & (
                (age < p.child_age_limit)
                | (student & (age < p.student_age_limit))
                | disabled
            )
        )
        qualifies_as_parent = (age > p.parent_min_age) | disabled
        dependents = tax_unit.sum(
            is_dep & where(parent, qualifies_as_parent, qualifies_as_child)
        )

        # § 27(b)(6): one claimant may claim a given dependent. Assign the
        # allowance to the sole monetarily eligible spouse, otherwise to
        # the tax-unit head, as a proxy for the claim's actual designation.
        is_head = tax_unit.members("is_tax_unit_head", period)
        is_spouse = tax_unit.members("is_tax_unit_spouse", period)
        eligible = tax_unit.members("mi_ui_monetarily_eligible", period)
        head_eligible = tax_unit.any(is_head & eligible)
        spouse_eligible = tax_unit.any(is_spouse & eligible)
        assign_to_spouse = spouse_eligible & ~head_eligible
        claimant = where(
            assign_to_spouse,
            person("is_tax_unit_spouse", period),
            person("is_tax_unit_head", period),
        )

        # A married claimant's other spouse with no employment income is
        # treated as supported by the claimant, as in Pennsylvania's UC.
        employment = tax_unit.members("employment_income", period)
        other_employment = where(
            assign_to_spouse,
            tax_unit.sum(is_head * employment),
            tax_unit.sum(is_spouse * employment),
        )
        married = tax_unit("tax_unit_married", period)
        other_is_dependent = where(
            assign_to_spouse,
            tax_unit.any(is_head & is_dep),
            tax_unit.any(is_spouse & is_dep),
        )
        supported_spouse = married & (other_employment == 0) & ~other_is_dependent
        count = min_(dependents + supported_spouse, p.max_count)
        return where(claimant, count * p.amount, 0)
