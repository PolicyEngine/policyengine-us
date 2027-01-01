from policyengine_us.model_api import *
from policyengine_us.tools.cash_assets import cash_assets_without
from policyengine_us.variables.gov.states.wa.dshs.tanf.benefit.wa_tanf_assistance_unit_size import (
    get_wa_ssi_applies,
)

# This list must mirror spm_unit_cash_assets.adds.
CASH_ACCOUNTS = ["bank_account_assets", "stock_assets", "bond_assets"]


def get_wa_savings_left_out_for_ssi(spm_unit, period, parameters):
    """The savings of people on SSI (WAC 388-470-0045(2)(l))."""
    person = spm_unit.members
    own_cash = add(person, period.this_year, CASH_ACCOUNTS)
    on_ssi = get_wa_ssi_applies(person, period, parameters)
    return spm_unit.sum(where(on_ssi, own_cash, 0))


class wa_tanf_countable_resources(Variable):
    value_type = float
    entity = SPMUnit
    label = "Countable resources for Washington TANF"
    unit = USD
    definition_period = MONTH
    quantity_type = STOCK
    reference = (
        "https://app.leg.wa.gov/wac/default.aspx?cite=388-470-0005",
        "https://app.leg.wa.gov/wac/default.aspx?cite=388-470-0045",
        "https://app.leg.wa.gov/wac/default.aspx?cite=388-470-0070",
    )
    defined_for = StateCode.WA

    def formula(spm_unit, period, parameters):
        # WAC 388-470-0045(2)(l) leaves out the resources of an SSI recipient, so
        # they don't count in the months in which the person gets SSI. Cash entered
        # only for the whole family has no owner and counts in full.
        on_ssi = get_wa_ssi_applies(spm_unit.members, period, parameters)
        cash_assets = cash_assets_without(
            spm_unit, period.this_year, on_ssi, CASH_ACCOUNTS
        )
        vehicle_count = spm_unit.household("household_vehicles_owned", period.this_year)
        vehicle_value = spm_unit.household("household_vehicles_value", period.this_year)
        vehicle_debt = spm_unit.household("household_vehicles_debt", period.this_year)

        # Washington counts some non-home real property, but current CPS
        # inputs do not distinguish homestead from other property. To avoid
        # counting the excluded home as a TANF resource, only liquid assets
        # and countable vehicle equity are modeled here until a non-homestead
        # property input exists.
        # Approximate the exclusion of one transportation vehicle by using
        # average equity for each additional vehicle.
        vehicle_equity = max_(vehicle_value - vehicle_debt, 0)
        average_vehicle_equity = vehicle_equity / max_(vehicle_count, 1)
        countable_vehicle_equity = average_vehicle_equity * max_(vehicle_count - 1, 0)
        return cash_assets + countable_vehicle_equity
