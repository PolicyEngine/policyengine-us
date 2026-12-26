from policyengine_us.model_api import *
from policyengine_us.tools.social_security_inputs import holds_dataset_inputs


HEATING_COOLING_INPUTS = (
    "heating_type",
    "heating_expense",
    "has_heating_expense",
    "has_cooling_expense",
    "has_heating_cooling_expense",
    "heating_cooling_expense",
)
ELECTRICITY = ["pre_subsidy_electricity_expense"]
# These also cook and heat water. The other fuels heat the home.
GASES = ["gas_expense", "bottled_gas_expense"]
OTHER_FUELS = [
    "fuel_oil_expense",
    "wood_expense",
    "coal_expense",
    "other_heating_fuel_expense",
]


def missing_heating_cooling_data(simulation):
    # Count supplied zeros and inherited inputs, but ignore cached formulas. A
    # household extracted from a data file is treated as it is in the file.
    return holds_dataset_inputs(simulation) and not any(
        simulation.get_holder(name).get_input_periods(simulation.branch_name)
        for name in HEATING_COOLING_INPUTS
    )


def rules_out_heating_and_cooling_costs(spm_unit, period):
    """Whether a household's rent and bills rule out a heating or cooling cost
    apart from its rent, on a file without heating or cooling inputs. A rent
    entry counts unless a bill contradicts it. Where the entries leave the
    question open, the answer is false."""
    simulation = spm_unit.simulation

    def file_holds(bills):
        return all(
            simulation.get_holder(name).get_input_periods(simulation.branch_name)
            for name in bills
        )

    def pays(bills):
        # Another family in the home may share its bill, so count that one too.
        pays_bill = spm_unit.project(add(spm_unit, period, bills) > 0)
        return spm_unit.household.any(pays_bill)

    no_electricity = ~pays(ELECTRICITY)
    no_other_fuel = ~pays(OTHER_FUELS)
    no_bill = no_electricity & no_other_fuel & ~pays(GASES)
    utilities_in_rent = ~spm_unit.household("tenant_pays_utilities", period)
    # Heat in the rent leaves cooling open, and cooling runs on electricity.
    heat_in_rent = spm_unit("heat_expense_included_in_rent", period)
    return (
        (utilities_in_rent & no_bill)
        | (heat_in_rent & file_holds(ELECTRICITY) & no_electricity & no_other_fuel)
        | (file_holds(ELECTRICITY + GASES + OTHER_FUELS) & no_bill)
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
        "bills rule out a heating or cooling cost of its own. For all others "
        "the 2025 limit is switched off and repealing it there gives exactly "
        "$0. That is not an estimate of its effect. To compare a reform with "
        "its baseline, set a heating or cooling input on both. Three kinds of "
        "household count as having no such cost: tenant_pays_utilities is false "
        "and the file shows no electricity or fuel bill for the home; "
        "heat_expense_included_in_rent is true and the file holds electricity "
        "bills but shows none for the home, and no bill for a fuel other than "
        "gas; or the file holds electricity and all six fuel bills and shows "
        "none for the home."
    )
    definition_period = MONTH
    reference = (
        "https://www.ecfr.gov/current/title-7/section-273.9#p-273.9(d)(6)(iii)(A)(3)",
        "https://www.ecfr.gov/current/title-7/section-273.9#p-273.9(d)(6)(iii)(D)(1)",
        "https://www.law.cornell.edu/uscode/text/7/2014#e_6_C_ii_I",
        "https://www.law.cornell.edu/uscode/text/7/2014#e_6_C_iv_I",
        "https://www.govinfo.gov/content/pkg/PLAW-119publ21/html/PLAW-119publ21.htm",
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
                keeps_sua = keeps_sua | ~rules_out_heating_and_cooling_costs(
                    spm_unit, period
                )
            deemed_sua = always_sua & keeps_sua
        sua_is_defined = p.standard.active[region].astype(bool)
        lua_is_defined = lua.active[region].astype(bool)
        # Under 7 CFR 273.9(d)(6)(iii)(A)(3), including telephone in the LUA
        # is a state option; where the state excludes it, a phone bill does
        # not count toward the two-utility LUA qualification.
        lua_includes_phone = lua.includes_phone[region].astype(bool)
        has_phone = spm_unit("has_phone_expense", period)
        lua_qualifying_bills = distinct_utility_bills - (
            has_phone & ~lua_includes_phone
        )
        one_bill = lua.one_bill[region].astype(bool)
        has_non_phone_bill = distinct_utility_bills > has_phone
        meets_lua_count = (lua_qualifying_bills >= 2) | (one_bill & has_non_phone_bill)
        return select(
            [
                sua_is_defined & (has_heating_cooling | deemed_sua),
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
