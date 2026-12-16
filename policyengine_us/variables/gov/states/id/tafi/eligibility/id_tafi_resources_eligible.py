from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.id.tafi.eligibility.id_tafi_cash_assets import (
    id_tafi_cash_assets,
)


class id_tafi_resources_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Idaho TAFI resources eligible"
    definition_period = MONTH
    reference = (
        # Archived §§ 200–201, 208, PDF pages 14–15
        "https://adminrules.idaho.gov/rules/2021%20Archive/16/160308.pdf#page=14",
        "https://adminrules.idaho.gov/rules/2025%20Archive/16/160308.pdf#page=14",
        "https://adminrules.idaho.gov/rules/current/16/160308.pdf#page=3",
    )
    defined_for = StateCode.ID

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.id.tafi.resources
        # Per IDAPA 16.03.08.200: Resources must not exceed $5,000
        resources = spm_unit("spm_unit_cash_assets", period.this_year)
        return resources <= p.limit

    def formula_2021_07_01(spm_unit, period, parameters):
        limit = parameters(period).gov.states.id.tafi.resources.limit
        monthly_cash = spm_unit("id_tafi_cash_assets", period)
        cash_assets = where(
            monthly_cash == id_tafi_cash_assets.default_value,
            spm_unit("spm_unit_cash_assets", period.this_year),
            monthly_cash,
        )
        equity = spm_unit("id_tafi_countable_real_estate_equity", period)
        resources = cash_assets + max_(equity, 0)
        # Compare whole cents because inputs are stored as float32.
        return round_(resources.astype(float), 2) <= limit
