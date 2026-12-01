from policyengine_us.model_api import *


class ne_adc_resources_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Nebraska ADC resources eligible"
    definition_period = YEAR
    reference = (
        "https://nebraskalegislature.gov/laws/statutes.php?statute=68-1726",
        "https://nebraskalegislature.gov/laws/statutes.php?statute=68-1713",
        "https://rules.nebraska.gov/api/fileStorage/GetAsByteArray/chapter-pdfs/468%20NAC%202%20%2808-29-2022%29.pdf#page=7",
    )
    defined_for = StateCode.NE

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.ne.dhhs.adc
        # Count explicitly modeled liquid financial assets.
        countable_resources = spm_unit("spm_unit_cash_assets", period)
        size = spm_unit("spm_unit_size", period)
        # Resource limits: $4,000 for 1 person, $6,000 for 2+ persons
        limit = p.resources.limit.calc(size)
        return countable_resources <= limit

    def formula_1995_01_01(spm_unit, period, parameters):
        p = parameters(period).gov.states.ne.dhhs.adc
        cash_assets = spm_unit("spm_unit_cash_assets", period)
        # The household input represents available, nonexempt equity.
        real_estate_equity = spm_unit.household(
            "household_other_real_estate_equity", period
        )
        countable_resources = cash_assets + max_(real_estate_equity, 0)
        return countable_resources <= p.resources.limit.calc(
            spm_unit("spm_unit_size", period)
        )
