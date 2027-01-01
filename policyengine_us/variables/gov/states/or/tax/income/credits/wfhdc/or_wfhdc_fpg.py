from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.tax_unit_fpg import fpg


class or_wfhdc_fpg(Variable):
    value_type = float
    entity = TaxUnit
    label = "Federal poverty guideline for the Oregon working family household and dependent care credit"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.OR
    reference = (
        "https://www.oregon.gov/dor/forms/FormsPubs/schedule-or-wfhdc-inst_101-195-1_2019.pdf#page=6",
        "https://www.oregon.gov/dor/forms/FormsPubs/schedule-or-wfhdc-inst_101-195-1_2025.pdf#page=6",
        "https://www.oregonlegislature.gov/bills_laws/archive/2017ors315.pdf#page=30",
        "https://www.oregonlegislature.gov/bills_laws/ors/ors315.html",
    )

    def formula(tax_unit, period, parameters):
        size = tax_unit("or_wfhdc_household_size", period)
        state_group = tax_unit.household("state_group_str", period)
        # An entered tax_unit_fpg stands as long as the whole return counts.
        return where(
            size == tax_unit("tax_unit_size", period),
            tax_unit("tax_unit_fpg", period),
            fpg(size, state_group, period, parameters),
        )
