from policyengine_us.model_api import *


class school_meal_categorical_eligibility_months(Variable):
    value_type = int
    entity = SPMUnit
    label = "Months of the year household school meal categorical eligibility covers"
    unit = "month"
    definition_period = YEAR
    default_value = MONTHS_IN_YEAR
    documentation = (
        "Months of the year that the household's categorical eligibility for "
        "free school meals covers: zero without it, otherwise the months from "
        "the first month of SNAP or reported SNAP or TANF receipt through "
        "December. A school district's eligibility determination stays in "
        "effect for the school year, so the months after the assistance stops "
        "still count. The model uses the first month of assistance as a proxy "
        "for the determination. TANF benefits and FDPIR, which the model "
        "computes by year, homelessness, and a supplied "
        "meets_school_meal_categorical_eligibility or one a reform changes, "
        "cover the whole year. Each "
        "child's own categorical eligibility applies to that child for the "
        "whole year, through the child meal tiers. Supplied months take "
        "precedence over categorical eligibility, supplied or not. Where the "
        "model does not calculate the months, as for a neutralized variable, "
        "they default to twelve."
    )
    reference = "https://www.ecfr.gov/current/title-7/section-245.6#p-245.6(c)(1)"

    def formula(spm_unit, period, parameters):
        category = spm_unit("meets_school_meal_categorical_eligibility", period)
        # A supplied categorical eligibility, or one a reform changes, names
        # no month.
        if has_input_for_period(
            spm_unit.simulation, "meets_school_meal_categorical_eligibility", period
        ) or reform_changed_variable(
            spm_unit.simulation.tax_benefit_system,
            "meets_school_meal_categorical_eligibility",
            period,
        ):
            return where(category, MONTHS_IN_YEAR, 0)
        months = np.zeros(spm_unit.count, dtype=int)
        if not category.any():
            return months
        # Test each program on its own, so that one program's negative
        # amount cannot hide another's positive one. Programs the model
        # measures by year cover the year.
        monthly_programs = []
        programs = parameters(period).gov.usda.school_meals.categorical_eligibility
        for program in programs:
            variable = spm_unit.entity.get_variable(program, check_existence=True)
            if variable.definition_period == MONTH:
                monthly_programs.append(program)
            else:
                qualifies = add(spm_unit, period, [program]) > 0
                months = where(qualifies, MONTHS_IN_YEAR, months)
        if monthly_programs and (months[category] == 0).any():
            for index, month in enumerate(period.get_subperiods(MONTH)):
                for program in monthly_programs:
                    starts = (months == 0) & (add(spm_unit, month, [program]) > 0)
                    months = where(starts, MONTHS_IN_YEAR - index, months)
        # Categorical eligibility casts the year's sum of the programs to
        # true or false, so a negative sum with no positive month also
        # qualifies. Such a household keeps the year.
        return where(category, where(months > 0, months, MONTHS_IN_YEAR), 0)
