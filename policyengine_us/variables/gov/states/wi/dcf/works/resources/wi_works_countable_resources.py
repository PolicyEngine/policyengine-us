from policyengine_us.model_api import *


class wi_works_countable_resources(Variable):
    value_type = float
    entity = SPMUnit
    label = "Wisconsin Works countable resources"
    unit = USD
    definition_period = YEAR
    quantity_type = STOCK
    reference = (
        "https://docs.legis.wisconsin.gov/document/statutes/49.145(3)(a)",
        # PDF pages 146, 148-149
        "https://dcf.wisconsin.gov/manuals/w-2-manual/Production/assets/pdf/W2ManualRelease2602.pdf#page=146",
        "https://docs.legis.wisconsin.gov/code/register/2021/790b/insert/dcf101.pdf#page=5",
    )
    defined_for = StateCode.WI

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        member = person("wi_works_group_member", period)
        liquid_assets = spm_unit("spm_unit_cash_assets", period) - spm_unit.sum(
            where(
                member,
                0,
                add(
                    person,
                    period,
                    ["bank_account_assets", "stock_assets", "bond_assets"],
                ),
            )
        )
        vehicle_value = spm_unit.household("household_vehicles_value", period)
        p = parameters(period).gov.states.wi.dcf.works.asset
        countable_vehicle = max_(vehicle_value - p.vehicle_exclusion, 0)
        household = spm_unit.household
        available = person("wi_works_available_other_real_estate_equity", period)
        has_share = available >= 0
        reported_equity = spm_unit.sum(where(member & has_share, available, 0))

        # A household total can be assigned when the whole household is in the
        # group or the group contains all identified second-residence owners.
        owner = person("second_residence_value", period) > 0
        owners_in_group = spm_unit.sum(member & owner)
        can_assign_total = (spm_unit.sum(member) == household.nb_persons()) | (
            (owners_in_group > 0) & (owners_in_group == household.sum(owner))
        )
        household_equity = household("household_other_real_estate_equity", period)
        legacy_equity = where(can_assign_total, max_(household_equity, 0), 0)
        other_real_estate = where(
            household.any(has_share), reported_equity, legacy_equity
        )
        return liquid_assets + countable_vehicle + other_real_estate
