from policyengine_us.model_api import *


class ne_adc_countable_real_estate_equity(Variable):
    value_type = float
    entity = SPMUnit
    label = "Nonexempt real estate equity counted for Nebraska ADC"
    documentation = (
        "Enter the month's net nonexempt nonhomestead equity that the unit "
        "owns or can access, including deemed equity. The household balance "
        "is used by default only when one SPM unit contains the entire household. "
        "For a shared household, enter each unit's available share."
    )
    definition_period = MONTH
    unit = USD
    quantity_type = STOCK
    reference = "https://rules.nebraska.gov/api/fileStorage/GetAsByteArray/chapter-pdfs/468%20NAC%202%20%2808-29-2022%29.pdf#page=8"

    def formula_1995_01_01(spm_unit, period, parameters):
        entire_household = spm_unit.nb_persons() == spm_unit.household.nb_persons()
        household_equity = spm_unit.household(
            "household_other_real_estate_equity", period.this_year
        )
        return where(entire_household, household_equity, 0)
