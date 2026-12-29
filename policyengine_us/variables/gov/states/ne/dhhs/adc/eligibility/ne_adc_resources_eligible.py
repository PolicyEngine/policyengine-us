from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ne.dhhs.adc.eligibility.ne_adc_countable_cash_assets import (
    _countable_cash,
    _entered_units,
)


class ne_adc_resources_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Nebraska ADC resources eligible"
    definition_period = MONTH
    quantity_type = STOCK
    documentation = "A year-level result reports eligibility in December."
    reference = (
        "https://nebraskalegislature.gov/laws/statutes.php?statute=68-1726",
        "https://nebraskalegislature.gov/laws/statutes.php?statute=68-1713",
        "https://rules.nebraska.gov/api/fileStorage/GetAsByteArray/chapter-pdfs/468%20NAC%202%20%2808-29-2022%29.pdf#page=7",
    )
    defined_for = StateCode.NE

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.ne.dhhs.adc
        cash_assets = spm_unit("ne_adc_countable_cash_assets", period)
        real_estate_equity = spm_unit("ne_adc_countable_real_estate_equity", period)
        name = "ne_adc_countable_cash_assets"
        if has_input_for_period(spm_unit.simulation, name, period):
            entered = _entered_units(spm_unit, name, period) | (cash_assets > 0)
            if not entered.all():
                cash_assets = where(
                    entered, cash_assets, _countable_cash(spm_unit, period)
                )
        # Recover cents separately so float32 addition cannot move the boundary.
        cash = np.rint(cash_assets.astype(np.float64) * 100)
        equity = np.rint(max_(real_estate_equity, 0).astype(np.float64) * 100)
        limit = p.resources.limit.calc(spm_unit("ne_adc_grant_unit_size", period))
        return cash + equity <= limit * 100
