from policyengine_us.model_api import *


class pa_ui_dependent_allowance(Variable):
    """Weekly dependents' allowance under Pennsylvania Unemployment Compensation Law § 404(e)(3) (43 P.S. § 804(e)(3)).

    Section 404(e)(3) pays $5 for a dependent spouse, or for a dependent child
    when the claimant has no spouse, plus $3 for one other dependent child, at
    most $8 a week. A spouse with one child therefore gives $8, as does a
    claimant without a dependent spouse who has two children.

    Household structure stands in for the support tests. A spouse who is not
    monetarily eligible for Pennsylvania UI counts as a dependent spouse,
    living with and chiefly supported by the claimant, whatever the spouse
    earns. Dependent children are the tax unit's dependents under 18,
    credited to the tax-unit head or spouse; the support test and the
    infirmity exception for children 18 and older are not modeled. The
    statute pays the $5 child amount "if such eligible employe has no
    spouse"; the model, like L&I's benefit guide ("If you have no dependent
    spouse"), also pays it to a claimant whose spouse is not a dependent.

    When both spouses are monetarily eligible, § 404(e)(3) entitles "only one
    of them" to the allowances. The model credits them to the tax-unit head
    and gives the other spouse none. L&I's benefit guide instead lets each
    spouse claim up to two different children (candidate
    us-pa:ui-dependent-allowance-both-spouses).

    The allowance is paid with each week's compensation, full or partial, for
    at most pa_ui_max_weeks weeks (§ 404(e)(3)); pa_ui applies that limit.
    """

    value_type = float
    entity = Person
    label = "Pennsylvania UI weekly dependents' allowance"
    unit = USD
    definition_period = YEAR
    defined_for = "pa_ui_monetarily_eligible"
    reference = (
        "https://www.pa.gov/content/dam/copapwp-pagov/en/dli/documents/uc/uc_law.pdf#page=159",
        "https://www.pa.gov/agencies/dli/resources/for-claimants-workers/benefits-information/benefit-guide.html",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.pa.dli.unemployment_insurance.dependents
        marital_unit = person.marital_unit
        married = marital_unit.nb_persons() == 2
        eligible_in_couple = marital_unit.sum(
            marital_unit.members("pa_ui_monetarily_eligible", period)
        )
        both_eligible = married & (eligible_in_couple == 2)
        dependent_spouse = married & ~both_eligible
        is_head = person("is_tax_unit_head", period)
        is_spouse = person("is_tax_unit_spouse", period)
        tax_unit = person.tax_unit
        dependent_child = tax_unit.members("is_tax_unit_dependent", period) & (
            tax_unit.members("age", period) < p.child_age_limit
        )
        children = where(is_head | is_spouse, tax_unit.sum(dependent_child), 0)
        first = where(dependent_spouse | (children > 0), p.first_dependent_amount, 0)
        other_children = where(dependent_spouse, children, children - 1)
        other = where(other_children > 0, p.second_child_amount, 0)
        # Only one spouse receives the allowances when both qualify.
        return where(both_eligible & ~is_head, 0, first + other)
