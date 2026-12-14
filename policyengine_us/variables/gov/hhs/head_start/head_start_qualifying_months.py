from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.head_start.is_head_start_categorically_eligible import (
    HEAD_START_ASSISTANCE_AMOUNTS,
    HEAD_START_REPORTED_ASSISTANCE,
)


def head_start_share_of_year(person, period, eligibility):
    """Return the share of the year a Head Start or Early Head Start value
    covers.

    A supplied eligibility input, or one a reform changes, names no month,
    so it covers the year. Months outside zero to twelve count as the nearer
    bound.
    """
    if reform_changed_variable(person.simulation.tax_benefit_system, eligibility):
        return 1
    # A branch that supplies an input drops only the values calculated after
    # the input was first calculated or stored, and testing for an input
    # calculates nothing. So calculate the eligibility before testing for it.
    person(eligibility, period)
    if has_input_for_period(person.simulation, eligibility, period):
        return 1
    months = person("head_start_qualifying_months", period)
    return np.clip(months, 0, MONTHS_IN_YEAR) / MONTHS_IN_YEAR


class head_start_qualifying_months(Variable):
    value_type = int
    entity = Person
    label = "Months of the year Head Start eligibility covers"
    unit = "month"
    definition_period = YEAR
    documentation = (
        "Twelve, unless the family qualifies for Head Start categorically and "
        "only through assistance the model measures by month (SNAP, SSI, or "
        "reported SNAP, TANF or SSI receipt). Then it counts the months from "
        "the family's first month of that assistance through December. A "
        "child whom a program determines eligible stays eligible while "
        "participating, so the months after the assistance stops still "
        "count. The model uses the first month of assistance as a proxy for "
        "the determination. Income, homelessness, foster care, TANF benefits "
        "(which the model computes by year), a supplied "
        "is_head_start_categorically_eligible or one a reform changes, and "
        "supplied is_head_start_eligible and is_early_head_start_eligible "
        "cover the whole year. The programs come from the lists that "
        "is_head_start_categorically_eligible reads."
    )
    reference = (
        "https://www.ecfr.gov/current/title-45/section-1302.12#p-1302.12(j)",
        # ACF IM 22-03 interprets SNAP as qualifying public assistance
        # under 45 CFR 1302.12(c)(1)(ii).
        "https://www.headstart.gov/policy/im/acf-im-hs-22-03",
    )

    def formula(person, period, parameters):
        full_year = np.full(person.count, MONTHS_IN_YEAR)
        simulation = person.simulation
        # A branch that supplies an input drops only the values calculated
        # after the input was first calculated or stored, and testing for an
        # input calculates nothing. So calculate each eligibility tested
        # below before testing for it.
        person("is_head_start_eligible", period)
        person("is_early_head_start_eligible", period)
        # Supplied eligibility for both programs names no month.
        if has_input_for_period(
            simulation, "is_head_start_eligible", period
        ) and has_input_for_period(simulation, "is_early_head_start_eligible", period):
            return full_year
        # A categorical eligibility a reform changes names no month.
        if reform_changed_variable(
            simulation.tax_benefit_system, "is_head_start_categorically_eligible"
        ):
            return full_year
        categorical = person("is_head_start_categorically_eligible", period)
        # A supplied categorical eligibility names no month.
        if has_input_for_period(
            simulation, "is_head_start_categorically_eligible", period
        ):
            return full_year
        # Only categorical eligibility through assistance can start partway
        # through the year. Without categorical eligibility, any eligibility
        # covers the year.
        whole_year = (
            ~categorical
            | person("is_head_start_income_eligible", period)
            | person.household("is_homeless", period)
            | person("was_in_foster_care", period)
        )
        # Programs the model measures by year cover the year. Test each
        # program on its own, so that one program's negative amount cannot
        # hide another's positive one.
        monthly_programs = []
        for program in HEAD_START_ASSISTANCE_AMOUNTS + HEAD_START_REPORTED_ASSISTANCE:
            variable = person.entity.get_variable(program, check_existence=True)
            if variable.definition_period == MONTH:
                monthly_programs.append(program)
            else:
                whole_year = whole_year | (add(person.spm_unit, period, [program]) > 0)
        if whole_year.all():
            return full_year
        # Count from the first month with any monthly assistance.
        months = np.zeros(person.count, dtype=int)
        for index, month in enumerate(period.get_subperiods(MONTH)):
            assisted = np.zeros(person.count, dtype=bool)
            for program in monthly_programs:
                assisted = assisted | (add(person.spm_unit, month, [program]) > 0)
            months = where((months == 0) & assisted, MONTHS_IN_YEAR - index, months)
        # Categorical eligibility needs a positive total across the programs
        # or reported receipt in December, so the loop finds a first month for
        # every family that qualifies through them. A family it finds none for
        # keeps the year.
        return where(whole_year | (months == 0), MONTHS_IN_YEAR, months)
