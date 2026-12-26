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


def missing_heating_cooling_data(simulation):
    # Count supplied zeros and inherited inputs, but ignore cached formulas. A
    # household extracted from a data file is treated as it is in the file.
    return holds_dataset_inputs(simulation) and not any(
        simulation.get_holder(name).get_input_periods(simulation.branch_name)
        for name in HEATING_COOLING_INPUTS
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
        "the state's deemed standard allowance, so the 2025 limit is switched "
        "off there. Repealing it gives $0 for these households, which is not an "
        "estimate of its effect. Kentucky's rule for energy assistance above a "
        "yearly amount keeps the limit, so a repeal can still move Kentucky "
        "households. To compare a reform with its baseline, set a heating or "
        "cooling input on both."
    )
    definition_period = MONTH
    reference = (
        "https://www.ecfr.gov/current/title-7/section-273.9#p-273.9(d)(6)(iii)(A)(3)",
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
        if (
            p.heat_and_eat_requires_elderly_disabled
            and not missing_heating_cooling_data(spm_unit.simulation)
        ):
            elderly_disabled = spm_unit("has_snap_elderly_disabled_member", period)
            deemed_sua = always_sua & elderly_disabled
        # Some states also give the standard allowance to a household with more energy
        # assistance than a yearly threshold. Since P.L. 119-21, this too needs an
        # elderly or disabled member. The payments read here, for heating and for
        # cooling, are Kentucky's.
        state = spm_unit.household("state_code", period)
        energy_assistance = add(
            spm_unit, period.this_year, ["ky_liheap", "ky_liheap_cooling"]
        )
        assisted_sua = p.standard_with_energy_assistance[state].astype(bool) & (
            energy_assistance > p.energy_assistance_threshold
        )
        if p.heat_and_eat_requires_elderly_disabled:
            assisted_sua = assisted_sua & spm_unit(
                "has_snap_elderly_disabled_member", period
            )
        sua_is_defined = p.standard.active[region].astype(bool)
        lua_is_defined = lua.active[region].astype(bool)
        # Under 7 CFR 273.9(d)(6)(iii)(A)(3), including telephone in the LUA
        # is a state option; where the state excludes it, a phone bill does
        # not count toward the two-utility LUA qualification.
        lua_includes_phone = lua.includes_phone[region].astype(bool)
        has_phone = spm_unit("has_phone_expense", period)
        # Some regions list water and sewage as one item among the utilities.
        has_water_and_sewage = (spm_unit("water_expense", period) > 0) & (
            spm_unit("sewage_expense", period) > 0
        )
        counts_them_once = is_in(region, lua.water_and_sewage_count_once)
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
