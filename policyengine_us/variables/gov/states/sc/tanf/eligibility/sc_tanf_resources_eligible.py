from policyengine_us.model_api import *
from policyengine_us.tools.general import reform_changed_variable
from policyengine_us.variables.gov.states.sc.tanf.eligibility.sc_tanf_other_real_estate_equity import (
    _recover_stock_cents_f64,
    _sc_tanf_other_real_estate_equity_f64,
)

_CASH_ASSET_COMPONENTS = ("bank_account_assets", "stock_assets", "bond_assets")


def _sc_tanf_cash_assets_f64(spm_unit, period):
    year = period.this_year
    sim = spm_unit.simulation
    tbs = sim.tax_benefit_system
    total_raw = spm_unit("spm_unit_cash_assets", year)
    if has_input_for_period(
        sim, "spm_unit_cash_assets", year
    ) or reform_changed_variable(tbs, "spm_unit_cash_assets", year):
        total = _recover_stock_cents_f64(total_raw)
    else:
        person = spm_unit.members
        total = np.zeros(spm_unit.count, dtype=np.float64)
        for comp in _CASH_ASSET_COMPONENTS:
            total = total + spm_unit.sum(_recover_stock_cents_f64(person(comp, year)))
    person = spm_unit.members
    ssi_recipient = person("sc_tanf_ssi_recipient", period).astype(np.float64)
    excluded = np.zeros(spm_unit.count, dtype=np.float64)
    for comp in _CASH_ASSET_COMPONENTS:
        excluded = excluded + spm_unit.sum(
            _recover_stock_cents_f64(person(comp, year)) * ssi_recipient
        )
    return max_(total - excluded, 0.0)


def _sc_tanf_resources_eligible(spm_unit, period, parameters, include_real_estate):
    p = parameters(period).gov.states.sc.tanf.resources
    limit_f64 = np.float64(p.limit)
    # Read sc_tanf_countable_resources unconditionally so dependency tracking,
    # overrides, reforms, and abolitions propagate cleanly.
    assets = spm_unit("sc_tanf_countable_resources", period)
    sim = spm_unit.simulation
    tbs = sim.tax_benefit_system
    if has_input_for_period(
        sim, "sc_tanf_countable_resources", period
    ) or reform_changed_variable(tbs, "sc_tanf_countable_resources", period):
        return _recover_stock_cents_f64(assets) <= limit_f64

    cash_f64 = _sc_tanf_cash_assets_f64(spm_unit, period)
    if not include_real_estate:
        return np.round(cash_f64, 9) <= limit_f64

    equity_raw = spm_unit("sc_tanf_other_real_estate_equity", period)
    if has_input_for_period(
        sim, "sc_tanf_other_real_estate_equity", period
    ) or reform_changed_variable(tbs, "sc_tanf_other_real_estate_equity", period):
        equity_f64 = _recover_stock_cents_f64(equity_raw)
    else:
        equity_f64 = _sc_tanf_other_real_estate_equity_f64(spm_unit, period)
    return np.round(cash_f64 + max_(equity_f64, 0.0), 9) <= limit_f64


class sc_tanf_resources_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "South Carolina TANF resources eligible"
    definition_period = MONTH
    defined_for = StateCode.SC
    reference = "https://www.law.cornell.edu/regulations/south-carolina/S.C.-Code-Regs.-114-1140"  # Section (C)

    def formula(spm_unit, period, parameters):
        return _sc_tanf_resources_eligible(
            spm_unit, period, parameters, include_real_estate=False
        )

    def formula_1996_10_01(spm_unit, period, parameters):
        return _sc_tanf_resources_eligible(
            spm_unit, period, parameters, include_real_estate=True
        )
