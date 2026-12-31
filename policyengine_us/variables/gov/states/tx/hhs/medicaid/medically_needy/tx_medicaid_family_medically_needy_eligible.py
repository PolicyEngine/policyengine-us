from policyengine_us.model_api import *


class tx_medicaid_family_medically_needy_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Meets the Texas medically needy family financial test for an initial month"
    definition_period = MONTH
    defined_for = StateCode.TX
    reference = (
        # PDF pages 53,124
        "https://fhb.hhs.texas.gov/sites/default/files/documents/twh-26-4.pdf#page=53",
        "https://www.law.cornell.edu/regulations/texas/1-Tex-Admin-Code-SS-366-807",
        "https://www.law.cornell.edu/regulations/texas/1-Tex-Admin-Code-SS-366-823",
        "https://www.law.cornell.edu/cfr/text/42/435.831",
        "https://www.law.cornell.edu/regulations/texas/1-Tex-Admin-Code-SS-366-827",
        "https://www.law.cornell.edu/regulations/texas/1-Tex-Admin-Code-SS-366-843",
        "https://fhb.hhs.texas.gov/handbooks/texas-works-handbook/a-1220-limits",
        "https://fhb.hhs.texas.gov/handbooks/texas-works-handbook/a-1530-medical-dental-benefits",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.tx.hhs.medicaid.medically_needy.resource_limit
        year = period.this_year
        # A-1220 uses SNAP definitions and includes qualifying relatives
        # outside the MAGI unit. Family membership proxies the relationship,
        # so a relative listed in another family doesn't raise the limit.
        elderly_or_disabled = person("is_usda_elderly", year) | person(
            "is_usda_disabled", year
        )
        relative = person.family.sum(elderly_or_disabled) > elderly_or_disabled
        limit = where(relative, p.with_elderly_or_disabled_relative, p.standard)
        resources = person("tx_medicaid_family_medically_needy_resources", period)
        resource_test = person("is_pregnant", year) | (resources <= limit)
        spend_down = person("tx_medicaid_family_medically_needy_spend_down", period)
        expenses = person("medicaid_family_medically_needy_expenses", period)
        return resource_test & (expenses >= spend_down)
