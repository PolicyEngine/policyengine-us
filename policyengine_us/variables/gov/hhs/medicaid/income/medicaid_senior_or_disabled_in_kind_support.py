from policyengine_us.model_api import *


class medicaid_senior_or_disabled_in_kind_support(Variable):
    value_type = float
    entity = Person
    label = "In-kind support counted under Medicaid's rules for aged, blind, or disabled people"
    unit = USD
    definition_period = MONTH
    documentation = "SSI in-kind support and maintenance where the state's Medicaid rules for aged, blind, or disabled people count it, and zero where the state's own rule leaves it out."
    reference = (
        "https://www.ecfr.gov/current/title-42/section-435.601",
        "https://www.ecfr.gov/current/title-20/section-416.1130",
    )

    def formula(person, period, parameters):
        state = person.household("state_code_str", period)
        p = parameters(
            period
        ).gov.hhs.medicaid.eligibility.categories.senior_or_disabled.income
        return where(
            p.counts_in_kind_support[state].astype(bool),
            person("ssi_in_kind_support_and_maintenance_monthly", period),
            0,
        )
