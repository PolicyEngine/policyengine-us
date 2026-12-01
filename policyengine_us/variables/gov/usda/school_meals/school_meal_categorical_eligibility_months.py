from policyengine_us.model_api import *


def has_annual_school_meal_input(spm_unit, variable, period):
    simulation = spm_unit.simulation
    holder = simulation.get_holder(variable)
    return period in holder.get_input_periods(simulation.branch_name)


def _participates_in_any_program(spm_unit, period, programs):
    participating = np.zeros(spm_unit.count, dtype=bool)
    for program in programs:
        participating |= add(spm_unit, period, [program]) > 0
    return participating


def school_meal_household_categorical_months(spm_unit, period, parameters):
    """Count months from the household's first qualifying participation."""
    programs = parameters(period).gov.usda.school_meals.categorical_eligibility
    annual_programs = []
    monthly_programs = []
    for program in programs:
        variable = spm_unit.entity.get_variable(program, check_existence=True)
        if variable.definition_period == MONTH:
            monthly_programs.append(program)
        else:
            annual_programs.append(program)

    qualifying = _participates_in_any_program(spm_unit, period, annual_programs)
    months = qualifying.astype(int) * MONTHS_IN_YEAR
    for index, month in enumerate(period.get_subperiods(MONTH)):
        if qualifying.all():
            break
        participating = _participates_in_any_program(spm_unit, month, monthly_programs)
        months = where(participating & ~qualifying, MONTHS_IN_YEAR - index, months)
        qualifying |= participating
    return months


class school_meal_categorical_eligibility_months(Variable):
    value_type = int
    entity = SPMUnit
    label = "Months of the year school meal categorical eligibility covers"
    unit = "month"
    definition_period = YEAR
    documentation = (
        "Months of household-wide categorical eligibility for free school "
        "meals. The model counts from the first month of SNAP or reported "
        "SNAP or TANF receipt through December. Annual TANF, FDPIR and "
        "household homelessness cover the whole year. An annual eligibility "
        "input covers twelve months when true and zero when false. Each "
        "child's own categories apply through the child meal tiers. Callers "
        "can supply this variable directly to specify household timing."
    )
    reference = "https://www.ecfr.gov/current/title-7/section-245.6#p-245.6(c)(1)"

    def formula(spm_unit, period, parameters):
        category = "meets_school_meal_categorical_eligibility"
        if has_annual_school_meal_input(spm_unit, category, period):
            return spm_unit(category, period) * MONTHS_IN_YEAR
        return school_meal_household_categorical_months(spm_unit, period, parameters)
