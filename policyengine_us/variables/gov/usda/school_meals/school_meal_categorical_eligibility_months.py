from policyengine_core.parameters import get_parameter
from policyengine_us.model_api import *
from policyengine_us.variables.gov.usda.school_meals.reported_snap_or_tanf_before_december import (
    JANUARY_TO_JUNE,
    receipt_months_before_december,
)
from policyengine_us.variables.gov.usda.school_meals.school_meal_fpg import (
    meal_input_mask,
)


def covered_months(spm_unit, period, parameters):
    """The months that the household's category covers, and the months from the
    first of them through December.

    The two differ if reported receipt ended before July. Once somebody enters
    the months for one household, Core gives the others twelve. A household whose
    reported receipt ended before December keeps its own count instead.
    """
    name = "school_meal_categorical_eligibility_months"
    months = np.clip(spm_unit(name, period), 0, MONTHS_IN_YEAR)
    entered = meal_input_mask(spm_unit, name, period)
    before_july, from_july = receipt_months_before_december(spm_unit, period)
    reported = ~entered & (before_july + from_july > 0)
    if entered.any() and reported.any():
        own = school_meal_categorical_eligibility_months.formula(
            spm_unit, period, parameters
        )
        months = where(reported, own, months)
    early = reported & (before_july > 0) & (months > 0)
    return months, where(early, max_(months, before_july + JANUARY_TO_JUNE), months)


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
        "December, with one exception. When reported receipt alone qualifies "
        "the household and ends before December, it covers the rest of its "
        "own school year. January to May gives six months, March to May four, "
        "August to November five, and January to November twelve. "
        "A school district's eligibility determination stays in "
        "effect for the school year, so the months after the assistance stops "
        "still count. The model uses the first month of assistance as a proxy "
        "for the determination. TANF benefits and FDPIR, which the model "
        "computes by year, homelessness, a parameter in the list of qualifying "
        "programs whose value exceeds zero, and a supplied "
        "meets_school_meal_categorical_eligibility or one a reform changes, "
        "cover the whole year. The formula reads SNAP in every month of the "
        "year, as the categorical eligibility does, and reported receipt in "
        "every month while it calculates nothing in the year: no formula in "
        "effect, adds, subtracts or defined_for. Where a reform gives reported "
        "receipt a formula in the year, adds, subtracts or a defined_for, the "
        "formula reads it for the year, from December as the categorical "
        "eligibility does, and counts it as covering the year. A formula that "
        "starts after the year leaves its months as they are. Each child's own "
        "categorical eligibility applies to that child for the whole year, "
        "through the child meal tiers. Supplied months take precedence over "
        "categorical eligibility, supplied or not. Where the model does not "
        "calculate the months, as for a neutralized variable, they default to "
        "twelve."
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
        # measures by year cover the year, and so does reported receipt that
        # calculates in the year: Core reads it for the year from
        # December, and reading every month would calculate months main never
        # reads.
        system = spm_unit.simulation.tax_benefit_system
        monthly_programs = []
        programs = parameters(period).gov.usda.school_meals.categorical_eligibility
        for program in programs:
            if program == "reported_snap_or_tanf_before_december":
                continue
            if program not in system.variables:
                # Core reads a list entry that names no variable as a
                # parameter at the start of the period and adds its value,
                # which can be an array.
                value = get_parameter(system.parameters, program)(period.start)
                months = where(np.asarray(value) > 0, MONTHS_IN_YEAR, months)
                continue
            variable = system.variables[program]
            if reads_each_month(variable, period):
                monthly_programs.append(program)
            else:
                qualifies = add(spm_unit, period, [program]) > 0
                months = where(qualifies, MONTHS_IN_YEAR, months)
        if monthly_programs and (months[category] == 0).any():
            # Reported receipt that ended before December, with no other route:
            # each half of the year belongs to a school year of its own.
            before_july, from_july = receipt_months_before_december(spm_unit, period)
            receipt_alone = (
                (months == 0)
                & (add(spm_unit, period, monthly_programs) == 0)
                & (before_july + from_july > 0)
            )
            for index, month in enumerate(period.get_subperiods(MONTH)):
                for program in monthly_programs:
                    starts = (months == 0) & (add(spm_unit, month, [program]) > 0)
                    months = where(starts, MONTHS_IN_YEAR - index, months)
            months = where(receipt_alone, before_july + from_july, months)
        # Categorical eligibility casts the year's sum of the programs to
        # true or false, so a negative sum with no positive month also
        # qualifies. Such a household keeps the year.
        return where(category, where(months > 0, months, MONTHS_IN_YEAR), 0)
