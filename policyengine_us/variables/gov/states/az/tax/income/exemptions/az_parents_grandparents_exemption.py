from policyengine_us.model_api import *


class az_waives_parent_exemption(Variable):
    value_type = bool
    default_value = False
    entity = Person
    label = (
        "Arizona filer declines the parent or grandparent exemption for this dependent"
    )
    documentation = (
        "From 2019, set to true to decline the exemption for this dependent "
        "for the tax year. The dependent credit's usual limits still apply."
    )
    reference = (
        "https://www.azleg.gov/ars/43/01023.htm",
        "https://www.azleg.gov/ars/43/01073-01.htm",
    )
    definition_period = YEAR
    defined_for = StateCode.AZ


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

        relative = person("is_parent_or_grandparent_of_filer_or_spouse", period)

        age = person("age", period)
        age_eligible = age >= p.min_age

        ratio = person(
            "effective_share_of_care_and_support_costs_paid_by_tax_filer", period
        )
        support_eligible = ratio > p.cost_rate

        requires_assistance = person("az_requires_daily_living_assistance", period)
        lived_with_filer = (
            person("az_lived_with_filer_all_year", period)
            & person("lived_with_tax_filer_all_year", period)
            & person("eitc_child_lived_with_taxpayer_more_than_half_year", period)
        )
        eligible_parent_or_grandparent = (
            relative
            & age_eligible
            & support_eligible
            & requires_assistance
            & lived_with_filer
        )

        # The dependent credit first applies in 2019 (A.R.S. 43-1073.01).
        if period.start.year >= 2019:
            waived = person("is_tax_unit_dependent", period) & person(
                "az_waives_parent_exemption", period
            )
            eligible_parent_or_grandparent = eligible_parent_or_grandparent & ~waived

        return p.amount * eligible_parent_or_grandparent
