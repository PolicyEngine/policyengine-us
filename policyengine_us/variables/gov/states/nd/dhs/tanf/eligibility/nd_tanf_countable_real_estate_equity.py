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
        "that month. If one unit in a run enters it for a month, units that do not "
        "enter it read $0 for that month, so enter it for every unit. "
        "A new annual report always decides. Without one in the run, an old "
        "report carries over unless a single-return unit occupies the whole "
        "home and household equity has fallen from a positive amount to zero. "
        "If another unit reports this year, enter this unit's report again."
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
        reported_equity = spm_unit(
            "nd_tanf_reported_real_estate_equity", period.this_year
        )
        household_equity = max_(
            spm_unit.household("household_other_real_estate_equity", period.this_year),
            0,
        )
        is_whole_household = spm_unit.nb_persons() == spm_unit.household.nb_persons()
        year = period.this_year
        no_land = (reported_equity > 0) & (household_equity == 0) & is_whole_household
        if np.any(no_land) and not has_input_for_period(
            spm_unit.simulation, "nd_tanf_reported_real_estate_equity", year
        ):
            tax_id = spm_unit.members.tax_unit.reference_entity.members_entity_id
            single_return = spm_unit.min(tax_id) == spm_unit.max(tax_id)
            # A zero that the home itself entered after positive equity shows a
            # sale. Missing equity cannot displace the unit's earlier report.
            no_land &= newest_land_entry_is_zero(spm_unit, year)
            for offset in range(1, year.start.year - FIRST_MODELED_YEAR + 1):
                earlier = spm_unit.household(
                    "household_other_real_estate_equity", year.offset(-offset)
                )
                reported_equity = where(
                    no_land & single_return & (earlier > 0), 0, reported_equity
                )
        presumed_equity = where(is_whole_household, household_equity, 0)
        return where(reported_equity >= 0, reported_equity, presumed_equity)


def newest_land_entry_is_zero(spm_unit, year):
    """Whether the home's own newest land entry up to this year is $0.

    Once one home enters land for a year, the engine stores $0 for each home
    without an entry for that year.
    """
    name = "household_other_real_estate_equity"
    household = spm_unit.household.reference_entity
    found = np.zeros(household.count, dtype=bool)
    zero = np.zeros(household.count, dtype=bool)
    for offset in range(year.start.year - FIRST_MODELED_YEAR + 1):
        entry_year = year.offset(-offset)
        newest = reported(household, name, entry_year) & ~found
        zero |= newest & (household(name, entry_year) <= 0)
        found |= newest
    return spm_unit.value_from_first_person(household.project(zero))
