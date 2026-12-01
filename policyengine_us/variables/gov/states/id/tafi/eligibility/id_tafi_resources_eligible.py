from policyengine_us.model_api import *


class id_tafi_resources_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Idaho TAFI resources eligible"
    definition_period = MONTH
    reference = (
        # PDF pages 14-15
        "https://adminrules.idaho.gov/rules/2025%20Archive/16/160308.pdf#page=14",
        "https://adminrules.idaho.gov/rules/current/16/160308.pdf#page=3",
    )
    defined_for = StateCode.ID

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.id.tafi.resources
        # Per IDAPA 16.03.08.200: Resources must not exceed $5,000
        resources = spm_unit("spm_unit_cash_assets", period.this_year)
        return resources <= p.limit

    def formula_2022_03_17(spm_unit, period, parameters):
        limit = parameters(period).gov.states.id.tafi.resources.limit
        year = period.this_year
        cash_assets = spm_unit("spm_unit_cash_assets", year)
        real_estate_equity = spm_unit.household(
            "household_other_real_estate_equity", year
        )
        resources = cash_assets + real_estate_equity
        # Compare whole cents because inputs are stored as float32.
        return round_(resources.astype(float), 2) <= limit
