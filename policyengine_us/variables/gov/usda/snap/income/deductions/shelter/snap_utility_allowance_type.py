from policyengine_us.model_api import *
from policyengine_us.tools.general import has_input_for_period
from policyengine_us.tools.social_security_inputs import holds_dataset_inputs
from policyengine_us.variables.gov.usda.snap.income.deductions.shelter.snap_energy_assistance_helpers import (
    energy_assistance_could_count,
    energy_assistance_counts,
    has_complete_assistance_answers,
    has_complete_utility_inputs,
)


HEATING_COOLING_INPUTS = (
    "heating_type",
    "heating_expense",
    "has_heating_expense",
    "has_cooling_expense",
    "has_heating_cooling_expense",
    "heating_cooling_expense",
)
ELECTRICITY = ["pre_subsidy_electricity_expense"]
# Gas can heat the home, cook or heat water. The bill does not say which.
FUELS = [
    "gas_expense",
    "bottled_gas_expense",
    "fuel_oil_expense",
    "wood_expense",
    "coal_expense",
    "other_heating_fuel_expense",
]
# What a person or a tax unit pays for heat.
OWN_HEATING_COSTS = ["heating_expense_person", "heating_expenses"]
# What a tax unit pays for heat, entered for Colorado's rebate. Without an entry the
# model can fill in a share of the rent, which is no bill.
REBATE_HEATING_COST = "co_ptc_rebate_heat_expenses"


def missing_heating_cooling_data(simulation):
    # Count supplied zeros and inherited inputs, but ignore cached formulas. A
    # household extracted from a data file is treated as it is in the file.
    return holds_dataset_inputs(simulation) and not any(
        simulation.get_holder(name).get_input_periods(simulation.branch_name)
        for name in HEATING_COOLING_INPUTS
    )


def shows_no_heating_or_cooling_cost(spm_unit, period):
    """Whether a household's rent and bills show no heating or cooling cost
    apart from its rent, on a file without heating or cooling inputs. A bill for
    electricity or a heating fuel leaves the question open, and the answer is
    then false. An entered heating cost counts like a bill. A fuel whose bill the
    file does not hold stays unseen, and so does a flat charge."""

    def file_holds(bills):
        # Bills of another year say nothing about this one.
        return all(
            has_input_for_period(spm_unit.simulation, name, period.this_year)
            for name in bills
        )

    # Another family in the home may share its bill, so count that one too.
    costs = ELECTRICITY + FUELS + OWN_HEATING_COSTS
    pays_bill = add(spm_unit, period, costs) > 0
    # Heat in the rent leaves cooling open, and cooling runs on electricity.
    heat_in_rent = spm_unit("heat_expense_included_in_rent", period)
    if file_holds([REBATE_HEATING_COST]):
        # With heat in the rent, an entry can be a separate charge or a share of the
        # rent. It leaves the question open, as a bill does.
        pays_bill = pays_bill | (add(spm_unit, period, [REBATE_HEATING_COST]) > 0)
    no_bill = ~spm_unit.household.any(spm_unit.project(pays_bill))
    utilities_in_rent = ~spm_unit.household("tenant_pays_utilities", period)
    return no_bill & (
        utilities_in_rent
        | (heat_in_rent & file_holds(ELECTRICITY))
        | file_holds(ELECTRICITY + FUELS)
    )


class SNAPUtilityAllowanceType(Enum):
    SUA = "Standard Utility Allowance"
    LUA = "Limited Utility Allowance"
    IUA = "Individual Utility Allowance"
    NONE = "None"


class snap_utility_allowance_type(Variable):
    value_type = Enum
    possible_values = SNAPUtilityAllowanceType
    entity = SPMUnit
    label = "SNAP utility allowance eligibility"
    default_value = SNAPUtilityAllowanceType.NONE
    documentation = (
        "The type of utility allowance the SPM unit qualifies for. "
        "On a data file without any heating or cooling input, the model keeps "
        "the state's deemed standard allowance, unless a household's rent and "
        "bills show no heating or cooling cost of its own. For all others "
        "the 2025 limit is switched off and repealing it there gives $0, which "
        "is not an estimate of its effect. Kentucky's rule for energy assistance "
        "above a yearly amount keeps the limit, so a repeal can still move "
        "Kentucky households. To compare a reform with "
        "its baseline, set a heating or cooling input on both. The rent and "
        "bills count from the month in heat_and_eat_reads_rent_and_bills on, "
        "April 2026. That month is an approximation chosen here, not a date in "
        "a law: a household that was on SNAP before the 2025 limit loses the "
        "allowance at its next recertification at the latest under USDA's memo, "
        "and not before it in California. Three kinds of "
        "household count as showing no such cost. The file shows no bill for "
        "electricity or a heating fuel and no heating cost in their home, and "
        "tenant_pays_utilities is false; or heat_expense_included_in_rent is "
        "true and the file holds electricity bills for the year; or the file "
        "holds electricity and all six heating fuel bills for the year. This is "
        "an assumption. A household that pays for a fuel whose bill the file "
        "does not hold, such as firewood, or a flat charge for heating or "
        "cooling beside its rent, can lose an allowance that the law gives it. "
        "To prevent that, supply that bill, heating_expense_person, "
        "has_heating_expense or has_cooling_expense. In Massachusetts and New "
        "York one bill for water, sewer, trash or cooking gas gives the limited "
        "allowance, so a household whose bill the file does not hold can lose "
        "that too. Supply water_expense, sewage_expense or trash_expense. For "
        "cooking gas, supply gas_expense and set has_heating_expense to false, "
        "because a gas bill alone keeps the standard allowance."
    )
    definition_period = MONTH
    reference = (
        "https://www.ecfr.gov/current/title-7/section-273.9#p-273.9(d)(6)(iii)(A)(3)",
        "https://www.ecfr.gov/current/title-7/section-273.9#p-273.9(d)(6)(iii)(D)(1)",
        "https://www.ecfr.gov/current/title-7/section-273.9#p-273.9(d)(6)(iii)(D)(2)",
        "https://www.law.cornell.edu/uscode/text/7/2014#e_6_C_ii_I",
        "https://www.law.cornell.edu/uscode/text/7/2014#e_6_C_iv_I",
        "https://www.govinfo.gov/content/pkg/PLAW-119publ21/html/PLAW-119publ21.htm",
        "https://apps.legislature.ky.gov/law/kar/downloads/docs/14272/document.engrossed.pdf#page=6",
    )

    def formula(spm_unit, period, parameters):
        # The utility count and incurrence facts are YEAR-defined stocks
        # read at this MONTH period, so they are carried as is (no ÷12).
        distinct_utility_bills = spm_unit("count_distinct_utility_expenses", period)
        p = parameters(period).gov.usda.snap.income.deductions.utility
        lua = p.limited
        region = spm_unit.household("snap_utility_region_str", period)
        always_sua = spm_unit("snap_state_using_standard_utility_allowance", period)
        has_heating_cooling = spm_unit("has_heating_cooling_expense", period)
        # P.L. 119-21 section 10103(a) restricts energy-assistance deeming,
        # while actual heating or cooling expenses still qualify on their own.
        deemed_sua = always_sua
        if p.heat_and_eat_requires_elderly_disabled:
            keeps_sua = spm_unit("has_snap_elderly_disabled_member", period)
            if missing_heating_cooling_data(spm_unit.simulation):
                # Those already on SNAP lose it at a recertification at the latest.
                keeps_sua = keeps_sua | ~(
                    p.heat_and_eat_reads_rent_and_bills
                    & shows_no_heating_or_cooling_cost(spm_unit, period)
                )
            deemed_sua = always_sua & keeps_sua
        # Some states also give the standard allowance to a household with more than
        # $20 a year of energy assistance.
        complete = has_complete_utility_inputs(spm_unit, period, p)
        assisted_sua = (
            has_complete_assistance_answers(spm_unit, period, p)
            & energy_assistance_could_count(spm_unit, period, p)
            & energy_assistance_counts(spm_unit, period)
        )
        sua_is_defined = p.standard.active[region].astype(bool)
        lua_is_defined = lua.active[region].astype(bool)
        # Under 7 CFR 273.9(d)(6)(iii)(A)(3), including telephone in the LUA
        # is a state option; where the state excludes it, a phone bill does
        # not count toward the two-utility LUA qualification.
        lua_includes_phone = lua.includes_phone[region].astype(bool)
        has_phone = spm_unit("snap_has_qualifying_phone_expense", period)
        # Without a complete year, keep the previous count in every month.
        has_water_and_sewage = (spm_unit("water_expense", period) > 0) & (
            spm_unit("sewage_expense", period) > 0
        )
        counts_them_once = is_in(region, lua.water_and_sewage_count_once) & complete
        lua_qualifying_bills = (
            distinct_utility_bills
            - (has_phone & ~lua_includes_phone)
            - (has_water_and_sewage & counts_them_once)
        )
        one_bill = lua.one_bill[region].astype(bool)
        has_non_phone_bill = distinct_utility_bills > has_phone
        meets_lua_count = (lua_qualifying_bills >= 2) | (one_bill & has_non_phone_bill)
        return select(
            [
                sua_is_defined & (has_heating_cooling | deemed_sua | assisted_sua),
                lua_is_defined & meets_lua_count,
                (distinct_utility_bills > 0) | has_heating_cooling,
            ],
            [
                SNAPUtilityAllowanceType.SUA,
                SNAPUtilityAllowanceType.LUA,
                SNAPUtilityAllowanceType.IUA,
            ],
            default=SNAPUtilityAllowanceType.NONE,
        )
