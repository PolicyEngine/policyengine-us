from policyengine_us.model_api import *
from policyengine_us.tools.sc_oss_inputs import (
    MISSING_SC_OSS_BALANCE,
    SC_OSS_ASSET_INPUTS,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.income._annual_input import (
    annual_input,
)


def _countable_asset(person, period, asset):
    monthly = person(SC_OSS_ASSET_INPUTS[asset], period)
    annual = person(asset, period.this_year)
    return max_(
        where(monthly == np.float32(MISSING_SC_OSS_BALANCE), annual, monthly), 0
    )


class sc_ssi_state_supplement_countable_resources(Variable):
    value_type = float
    entity = Person
    definition_period = MONTH
    quantity_type = STOCK
    unit = USD
    label = "South Carolina OSS countable resources at the start of the month"
    documentation = (
        "Supply the person's countable balance after access, ownership, equity, "
        "and exclusion rules when those adjustments are known. Otherwise, "
        "the estimate uses bank accounts, stocks, bonds, and second home equity."
    )
    reference = (
        "https://img1.scdhhs.gov/mppm/SCMPPM/Chapter_402.docx",
        "https://img1.scdhhs.gov/mppm/SCMPPM/Chapter_403.docx",
    )

    def formula(person, period, parameters):
        reported = annual_input(person, period, "ssi_countable_resources")
        if reported is not None:
            return max_(reported, 0)

        bank = _countable_asset(person, period, "bank_account_assets")
        stocks = _countable_asset(person, period, "stock_assets")
        bonds = _countable_asset(person, period, "bond_assets")

        # Allocate a tax unit's secured debt to each owner by their interest.
        home_value = _countable_asset(person, period, "second_residence_value")
        unit_value = person.tax_unit.sum(home_value)
        share = home_value / where(unit_value > 0, unit_value, 1)
        debt = max_(
            person.tax_unit("second_home_mortgage_balance", period.this_year), 0
        )
        return bank + stocks + bonds + max_(home_value - debt * share, 0)
