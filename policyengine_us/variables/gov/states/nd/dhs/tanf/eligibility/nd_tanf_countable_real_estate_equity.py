from policyengine_us.model_api import *
from policyengine_us.tools.parameters import FIRST_MODELED_YEAR
from policyengine_us.variables.gov.states.de.dss.poc.de_poc_countable_income import (
    reported,
)


class nd_tanf_countable_real_estate_equity(Variable):
    value_type = float
    entity = SPMUnit
    label = "Countable real estate equity for North Dakota TANF"
    documentation = (
        "Equity in real estate other than the home that counts toward the asset "
        "limit. Property the household owns is presumed available, so a unit that is "
        "the whole household counts the household's other real estate equity unless it "
        "reports its own amount in nd_tanf_reported_real_estate_equity. The household "
        "total does not say who owns the property, so a unit that shares its home "
        "with another unit counts $0 until it reports its share. Rental property "
        "equity is not included. Enter it in household_rental_property_equity and "
        "leave it out of household_other_real_estate_equity, because the model cannot "
        "tell the two apart there. When equity changes within a year, enter this "
        "variable for the months concerned. An entered amount replaces the formula for "
        "that unit and month in the asset tests. Core displays zero for missing "
        "rows of a directly entered month. The tests restore their annual values. "
        "A current unit report controls. For a single return occupying the home, "
        "a later household entry can show new land after an exemption or a "
        "sale when positive household equity falls to zero."
    )
    definition_period = MONTH
    unit = USD
    quantity_type = STOCK
    reference = (
        # N.D.A.C. 75-02-01.2-21 to -23 and -63(6), PDF pages 17-20, 42
        "https://ndlegis.gov/information/acdata/pdf/75-02-01.2.pdf#page=17",
        # N.D.C.C. 50-09-29(1)(d) and (f)
        "https://ndlegis.gov/cencode/t50c09.pdf#page=15",
        "https://www.nd.gov/dhs/policymanuals/40019/400_19_55_05_10.htm",
    )
    defined_for = StateCode.ND

    def formula(spm_unit, period, parameters):
        return annual_equity(spm_unit, period.this_year)


def annual_equity(spm_unit, year):
    """Reconcile each unit's reports with actual changes reported by its home."""
    unit_name = "nd_tanf_reported_real_estate_equity"
    land_name = "household_other_real_estate_equity"
    household = spm_unit.household.reference_entity
    whole = spm_unit.nb_persons() == spm_unit.household.nb_persons()
    tax_id = spm_unit.members.tax_unit.reference_entity.members_entity_id
    sole = whole & (spm_unit.min(tax_id) == spm_unit.max(tax_id))
    equity = spm_unit.filled_array(-1.0)
    newer_land = spm_unit.filled_array(False)
    sale = spm_unit.filled_array(False)
    # Keep the household amount for calculated values and simulation
    # axes, which need not appear in a household's input dictionary.
    land = max_(spm_unit.household(land_name, year), 0)
    had_land = spm_unit.filled_array(False)
    # Read this year's report even if nobody entered one. Core then
    # recalculates the grant when a branch enters the first report.
    spm_unit(unit_name, year)
    # Apply changes in time order. A unit report wins over household
    # evidence in the same year, including a current exemption.
    for offset in range(max_(year.start.year - FIRST_MODELED_YEAR, 0), -1, -1):
        when = year.offset(-offset)
        home_entry = reported(household, land_name, when)
        if np.any(home_entry):
            changed = spm_unit.value_from_first_person(household.project(home_entry))
            land = where(changed, max_(spm_unit.household(land_name, when), 0), land)
            newer_land |= changed
            sale = where(changed, had_land & (land == 0), sale)
            had_land |= changed & (land > 0)
        if has_input_for_period(spm_unit.simulation, unit_name, when):
            # Core stores the default, -1, for a unit without an entry.
            amount = spm_unit(unit_name, when)
            valid = amount >= 0
            equity = where(valid, amount, equity)
            newer_land &= ~valid
    purchase = (land > 0) & (equity == 0)
    use_home = (equity < 0) | (sole & newer_land & (sale | purchase))
    return where(use_home, where(whole, land, 0), equity)


def countable_equity(spm_unit, period):
    """An override replaces the monthly formula for all rows in Core."""
    name = "nd_tanf_countable_real_estate_equity"
    amount = spm_unit(name, period)
    entered = reported(spm_unit, name, period)
    if np.any(entered) and not np.all(entered):
        return where(entered, amount, annual_equity(spm_unit, period.this_year))
    return amount
