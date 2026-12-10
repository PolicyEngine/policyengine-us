from policyengine_us.model_api import *


class pa_ui_dependent_allowance(Variable):
    """Weekly allowance under 43 P.S. § 804(e)(3); tax-unit relationships proxy for support."""

    value_type = float
    entity = Person
    label = "Pennsylvania UI weekly dependent allowance"
    unit = USD
    definition_period = YEAR
    defined_for = "pa_ui_monetarily_eligible"
    reference = (
        "https://www.pa.gov/content/dam/copapwp-pagov/en/dli/documents/uc/uc_law.pdf#page=159",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.pa.dli.unemployment_insurance.dependents
        mu = person.marital_unit
        eligible = mu.members("pa_ui_monetarily_eligible", period)
        has_spouse = (mu.nb_persons() == 2) & (mu.sum(eligible) == 1)
        tu = person.tax_unit
        child = tu.members("is_tax_unit_dependent", period) & (
            tu.members("age", period) < p.child_age_limit
        )
        adult = person("is_tax_unit_head", period) | person(
            "is_tax_unit_spouse", period
        )
        both = (
            tu.sum(
                tu.members("pa_ui_monetarily_eligible", period)
                & (
                    tu.members("is_tax_unit_head", period)
                    | tu.members("is_tax_unit_spouse", period)
                )
            )
            > 1
        )
        credited = adult & (~both | person("is_tax_unit_head", period))
        child_count = tu.sum(child)
        return where(
            has_spouse,
            p.first_dependent_amount,
            where(credited & (child_count > 0), p.first_dependent_amount, 0),
        ) + where(credited & (child_count > 1), p.second_child_amount, 0)
