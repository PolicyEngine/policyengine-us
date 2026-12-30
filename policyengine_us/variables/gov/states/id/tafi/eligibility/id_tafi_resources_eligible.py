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
        return round_(resources.astype(float), 2) <= p.limit

    def formula_2021_07_01(spm_unit, period, parameters):
        # From July 2026 §102 leaves countability to DHW. Carrying forward
        # the archived resource cap is an unverified assumption.
        limit = parameters(period).gov.states.id.tafi.resources.limit
        monthly_cash = spm_unit("id_tafi_cash_assets", period)
        # A caretaker may apply for the children alone. The annual SPM
        # total cannot separate their assets from the caretaker's.
        child_only = spm_unit.members("id_tafi_child_only_recipient", period)
        annual_cash = spm_unit("spm_unit_cash_assets", period.this_year)
        members = spm_unit.members("id_tafi_family_member", period)
        if child_only.any() or (~members).any():
            balances = add(
                spm_unit.members,
                period.this_year,
                ["bank_account_assets", "stock_assets", "bond_assets"],
            )
            # A unit-only balance cannot be attributed to an outsider.
            annual_cash = where(
                spm_unit.any(~members)
                & (
                    round_(annual_cash.astype(float), 2)
                    == round_(spm_unit.sum(balances), 2)
                ),
                spm_unit.sum(members * balances),
                annual_cash,
            )
            annual_cash = where(
                spm_unit.any(child_only),
                spm_unit.sum(child_only * balances),
                annual_cash,
            )
        cash_assets = where(
            monthly_cash == id_tafi_cash_assets.default_value,
            annual_cash,
            monthly_cash,
        )
        equity = spm_unit("id_tafi_countable_real_estate_equity", period)
        resources = max_(cash_assets, 0) + max_(equity, 0)
        # Compare whole cents because inputs are stored as float32.
        return round_(resources.astype(float), 2) <= limit
