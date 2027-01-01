from policyengine_us.model_api import *
from policyengine_us.variables.gov.local.ca.marin.general_relief.income.ca_marin_general_relief_net_income import (
    case_income,
)


class ca_marin_general_relief_liquid_asset_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    definition_period = MONTH
    label = "Eligible for the Marin County General Relief based on the liquid asset requirements"
    defined_for = "in_marin"
    reference = (
        "https://www.marincounty.gov/news-releases/county-general-relief-transitions-board-approved-standards-aid-regulations",
        "https://marin.granicus.com/MetaViewer.php?clip_id=12591&meta_id=1377147&view_id=33#page=22",
    )

    def formula(spm_unit, period, parameters):
        # Month-defined so the limit picks up the mid-year increase. Cash assets
        # are a year-defined stock, so read them with period.this_year to avoid
        # dividing the balance across months.
        year = period.this_year
        person = spm_unit.members
        cash = spm_unit("spm_unit_cash_assets", year)
        # Sections 4.6.3 and 4.7.3: an unmarried housemate is a separate case.
        # A home that entered only a total can't be divided.
        _, included = case_income(spm_unit, year, parameters)
        own = add(person, year, ["bank_account_assets", "stock_assets", "bond_assets"])
        divided = np.isclose(spm_unit.sum(own), cash, rtol=1e-6, atol=0.005)
        separate = spm_unit.any(~included) & divided
        cash = where(separate, np.round(spm_unit.sum(own * included), 2), cash)
        limit = spm_unit("ca_marin_general_relief_liquid_asset_limit", period)
        return cash <= limit
