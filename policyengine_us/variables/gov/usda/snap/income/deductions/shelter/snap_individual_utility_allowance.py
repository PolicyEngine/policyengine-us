from policyengine_us.model_api import *

# Incurrence variables that differ from the <type>_expense naming of the
# utility_types parameter entries. Electricity uses pre-subsidy expenses to
# avoid circular references since electricity subsidies depend on SNAP
# enrollment; the state-set gas and fuel standard (the FNS SUA table's gas
# and fuel column) covers metered gas and every deliverable or cooking fuel
# bill, so it reads the combined boolean.
EXPENSE_VARIABLE_OVERRIDES = {
    "electricity_expense": "pre_subsidy_electricity_expense",
    "gas_and_fuel_expense": "has_gas_and_fuel_expense",
}


class snap_individual_utility_allowance(Variable):
    value_type = float
    entity = SPMUnit
    label = "SNAP Individual Utility Allowance"
    unit = USD
    documentation = "The individual utility allowance deduction for SNAP"
    definition_period = MONTH
    reference = (
        "https://www.ecfr.gov/current/title-7/section-273.9#p-273.9(d)(6)(iii)(A)"
    )

    def formula(spm_unit, period, parameters):
        utility = parameters(period).gov.usda.snap.income.deductions.utility
        allowance_type = spm_unit("snap_utility_allowance_type", period)
        allowance_types = allowance_type.possible_values
        region = spm_unit.household("snap_utility_region_str", period)
        expense_types = utility.single.utility_types

        # HI and GU vary electricity, gas, and water by household size
        hh_size_states = utility.single.by_household_size.states
        is_hh_size_state = is_in(region, hh_size_states)
        spm_size = spm_unit("spm_unit_size", period)
        MAX_SPM_SIZE = 10
        capped_size = max_(1, min_(MAX_SPM_SIZE, spm_size))
        # Use HI as safe default key for non-HH-size states
        safe_region = where(is_hh_size_state, region, "HI")

        hh_size_utilities = {"electricity", "gas_and_fuel", "water"}

        sum_of_individual_allowances = 0
        for expense in expense_types:
            util_name = expense.replace("_expense", "")
            expense_variable = EXPENSE_VARIABLE_OVERRIDES.get(expense, expense)
            # The override may be a boolean incurrence variable; > 0 reads
            # both a dollar amount and a boolean as "incurs the expense".
            # These are YEAR-defined facts read at this MONTH period: a
            # dollar amount is divided by 12 and a boolean is carried as is,
            # which leaves the > 0 test unchanged either way.
            incurs_expense = spm_unit(expense_variable, period) > 0
            flat_val = utility.single[util_name][region]
            if util_name in hh_size_utilities:
                hh_val = utility.single.by_household_size[util_name][safe_region][
                    capped_size
                ]
                allowance = where(is_hh_size_state, hh_val, flat_val)
            else:
                allowance = flat_val
            sum_of_individual_allowances = (
                sum_of_individual_allowances + incurs_expense * allowance
            )

        ga_expenses = parameters(period).gov.states.ga.dfcs.snap.actual_utility_expenses
        if ga_expenses:
            # Georgia allows the average actual expense for a single utility,
            # except telephone, which retains its state standard. Annual bills
            # requested at the benefit month are divided by twelve by Core.
            ga_allowance = where(
                spm_unit("has_phone_expense", period),
                utility.single.phone[region],
                add(spm_unit, period, ga_expenses),
            )
            sum_of_individual_allowances = where(
                region == "GA", ga_allowance, sum_of_individual_allowances
            )
        return where(
            allowance_type == allowance_types.IUA,
            sum_of_individual_allowances,
            0,
        )
