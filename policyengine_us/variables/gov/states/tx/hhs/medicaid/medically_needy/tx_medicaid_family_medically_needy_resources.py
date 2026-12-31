from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.tx.hhs.medicaid.medically_needy._family_budget import (
    tx_medically_needy_budget,
)


class tx_medicaid_family_medically_needy_resources(Variable):
    value_type = float
    entity = Person
    label = "Texas medically needy family countable resources"
    definition_period = MONTH
    quantity_type = STOCK
    unit = USD
    defined_for = StateCode.TX
    reference = (
        "https://www.law.cornell.edu/regulations/texas/1-Tex-Admin-Code-SS-366-843",
        "https://www.law.cornell.edu/regulations/texas/1-Tex-Admin-Code-SS-366-845",
        "https://www.law.cornell.edu/regulations/texas/1-Tex-Admin-Code-SS-366-847",
        "https://fhb.hhs.texas.gov/handbooks/texas-works-handbook/a-1210-general-policy",
    )

    def formula(person, period, parameters):
        # The default covers identifiable liquid assets. Supply a net amount
        # for additional countable property, multiple vehicles or exclusions
        # requiring the source of funds. Household vehicle totals cannot
        # identify the highest-valued exempt vehicle or its owner.
        assets = add(
            person,
            period.this_year,
            ["bank_account_assets", "stock_assets", "bond_assets"],
        )
        ssi_recipient = person("receives_ssi", period) | (person("ssi", period) > 0)
        return tx_medically_needy_budget(
            person, period, where(ssi_recipient, 0, assets), parameters
        )
