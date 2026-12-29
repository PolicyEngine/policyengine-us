from policyengine_us.model_api import *


class az_parents_grandparents_exemption(Variable):
    value_type = float
    entity = Person
    label = "Arizona parents and grandparents exemption"
    unit = USD
    reference = "https://www.azleg.gov/ars/43/01023.htm"
    definition_period = YEAR
    defined_for = StateCode.AZ

    def formula(person, period, parameters):
        p = parameters(period).gov.states.az.tax.income.exemptions.parent_grandparent

        parent = person("is_parent_of_filer_or_spouse", period)
        grandparent = person("is_grandparent_of_filer_or_spouse", period)

        age = person("age", period)
        age_eligible = age >= p.min_age

        ratio = person(
            "effective_share_of_care_and_support_costs_paid_by_tax_filer", period
        )
        support_eligible = ratio > p.cost_rate

        requires_assistance = person("az_requires_daily_living_assistance", period)
        lived_with_filer = person("az_lived_with_filer_all_year", period)
        eligible_parent_or_grandparent = (
            (parent | grandparent)
            & age_eligible
            & support_eligible
            & requires_assistance
            & lived_with_filer
        )

        return p.amount * eligible_parent_or_grandparent
