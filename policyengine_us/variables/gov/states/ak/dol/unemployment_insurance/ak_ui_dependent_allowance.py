from policyengine_us.model_api import *


class ak_ui_dependent_allowance(Variable):
    value_type = float
    entity = Person
    label = "Alaska UI weekly dependent allowance"
    unit = USD
    definition_period = YEAR
    defined_for = "ak_ui_monetarily_eligible"
    reference = (
        "https://www.akleg.gov/basis/statutes.asp#23.20.350",
        "https://labor.alaska.gov/unemployment/policy/Misc.html?q=110626",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.ak.dol.unemployment_insurance.dependents
        tax_unit = person.tax_unit
        ages = tax_unit.members("age", period.this_year)
        dependents = tax_unit.members("is_tax_unit_dependent", period) & (
            ages < p.child_age_limit
        )
        count = tax_unit.sum(dependents)
        # Each parent the children live with may claim them on their own claim.
        claimant_count = where(person("is_tax_unit_head_or_spouse", period), count, 0)
        return min_(claimant_count, p.max_dependents) * p.amount
