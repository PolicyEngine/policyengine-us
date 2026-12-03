from policyengine_us.model_api import *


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
        # Compare the combined balance in cents to avoid float32 drift at the cap.
        countable_resources = np.round(
            np.asarray(cash_assets + max_(real_estate_equity, 0), dtype=np.float64), 2
        )
        return countable_resources <= p.resources.limit.calc(
            spm_unit("ne_adc_grant_unit_size", period)
        )
