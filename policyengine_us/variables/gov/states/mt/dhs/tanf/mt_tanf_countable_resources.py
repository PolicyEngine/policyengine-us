from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.mt.dhs.tanf.assistance_unit._mt_tanf_case import (
    _beside_expecting_woman,
)


class mt_tanf_countable_resources(Variable):
    value_type = float
    entity = SPMUnit
    label = "Montana Temporary Assistance for Needy Families (TANF) countable resources"
    unit = USD
    definition_period = MONTH
    quantity_type = STOCK
    reference = (
        "https://dphhs.mt.gov/assets/hcsd/tanfmanual/TANF4021May012021.pdf#page=1",
        "https://dphhs.mt.gov/assets/hcsd/tanfmanual/TANF403-1Jan012018.pdf#page=1",
        "https://dphhs.mt.gov/assets/hcsd/tanfmanual/TANF603.1.pdf#page=1",
        "https://www.law.cornell.edu/regulations/montana/Mont-Admin-r-37.78.401",
    )
    defined_for = StateCode.MT

    def formula(spm_unit, period, parameters):
        cash_assets = spm_unit("spm_unit_cash_assets", period.this_year)
        # Manual 603-1: "The resources owned exclusively by" the husband or the
        # unborn child's father "are excluded" when the woman alone is the case.
        person = spm_unit.members
        beside = _beside_expecting_woman(person, period, parameters)
        if beside.any():
            kinds = ["bank_account_assets", "stock_assets", "bond_assets"]
            entered = add(spm_unit, period.this_year, kinds)
            # A total entered for the unit doesn't say whose savings they are. But
            # another home's total stores 0 for a home without one.
            explained = (cash_assets == 0) | (np.abs(entered - cash_assets) < 0.005)
            married = spm_unit.any(beside & (person.marital_unit.nb_persons() == 2))
            counted = 0
            for kind in kinds:
                amount = person(kind, period.this_year)
                hers = spm_unit.sum(where(beside, 0, amount))
                his = spm_unit.sum(where(beside, amount, 0))
                # The survey behind these entries (SIPP, for example TJSCHKVAL)
                # gives each spouse half of a joint account. So only what he has
                # beyond hers is surely his alone. Either half can hold an odd cent.
                shared = where(his - hers < 0.015, his, hers)
                counted = counted + hers + where(married, shared, 0)
            cash_assets = where(spm_unit.any(beside) & explained, counted, cash_assets)
        vehicle_count = spm_unit.household("household_vehicles_owned", period.this_year)
        vehicle_value = spm_unit.household("household_vehicles_value", period.this_year)

        # Montana counts some non-home real property, but current CPS inputs
        # do not distinguish the excluded home from other property. Keep the
        # model conservative until we have a non-homestead property input.
        # Montana excludes one vehicle with the highest equity value. We only
        # observe total vehicle value and count, so approximate the countable
        # portion as the average value of vehicles beyond the first.
        # NOTE: This overstates countable resources when vehicles differ in
        # value (e.g., $11k + $1k → $6k countable vs $1k correct). A
        # highest_vehicle_value input would allow the exact rule.
        average_vehicle_value = where(
            vehicle_count > 0,
            vehicle_value / vehicle_count,
            0,
        )
        countable_vehicle_value = average_vehicle_value * max_(vehicle_count - 1, 0)
        return cash_assets + countable_vehicle_value
