from policyengine_us.model_api import *
from policyengine_us.tools.own_entries import reported
from policyengine_us.variables.gov.states.de.dss.poc.de_poc_provider_type import (
    DEPOCProviderType,
)


def _weekly_rate(person, period, parameters, special_needs):
    p = parameters(period).gov.states.de.dss.poc.rates
    provider_type = person("de_poc_provider_type", period)
    age_group = person("de_poc_age_group", period)
    is_center = provider_type == DEPOCProviderType.CENTER
    base_rate = where(
        is_center,
        p.center[age_group],
        p.family_home[age_group],
    )
    special_needs_rate = where(
        is_center,
        p.special_needs.center[age_group],
        p.special_needs.family_home[age_group],
    )
    rate = where(special_needs, special_needs_rate, base_rate)
    # DSSM 11006.4 pays only authorized days, at one fifth of the weekly rate.
    year = period.this_year
    days = person("childcare_days_per_week", year)
    part_week = (
        reported(person, "childcare_days_per_week", year) & (days > 0) & (days < 5)
    )
    return where(part_week, rate * days / 5, rate)


class de_poc_maximum_weekly_benefit(Variable):
    value_type = float
    entity = Person
    unit = USD
    label = "Delaware Purchase of Care maximum weekly benefit per child"
    definition_period = MONTH
    defined_for = "de_poc_eligible_child"
    reference = (
        "https://dhss.delaware.gov/dss/division-of-social-services/child-care-assistance/",
        "https://dhss.delaware.gov/wp-content/uploads/sites/2/dss/pdf/PurchaseofCareProviderHandbook_FINAL1_25_2023.pdf#page=79",
    )

    def formula(person, period, parameters):
        return _weekly_rate(
            person, period, parameters, person("is_disabled", period.this_year)
        )

    def formula_2026_10_01(person, period, parameters):
        return _weekly_rate(
            person, period, parameters, person("de_poc_special_needs_approved", period)
        )
