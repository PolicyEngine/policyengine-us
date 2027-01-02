from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.head_start.is_head_start_categorically_eligible import (
    HEAD_START_ASSISTANCE_AMOUNTS,
    HEAD_START_REPORTED_ASSISTANCE,
    head_start_de_tanf_recipient,
    head_start_fanf_eligible,
)


def head_start_share_of_year(person, period, eligibility):
    """Return the share of the year a Head Start or Early Head Start value
    covers.

    A supplied eligibility input, or one a reform changes, names no month,
    so it covers the year. Months outside zero to twelve count as the nearer
    bound.
    """
    if reform_changed_variable(
        person.simulation.tax_benefit_system, eligibility, period
    ):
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
    default_value = MONTHS_IN_YEAR
    documentation = (
        "Twelve, unless the family qualifies for Head Start categorically and "
        "only through assistance the model measures by month (SNAP, SSI, withheld TANF, "
        "New Hampshire FANF eligibility, Delaware TANF below the minimum grant, or "
        "reported SNAP, TANF or SSI receipt). Then it counts the months from "
        "the family's first month of that assistance through December. A child "
        "whom a program determines eligible stays eligible while participating, "
        "so the months after the assistance stops still count. The model uses "
        "the first month of assistance as a proxy for the determination. "
        "Income, homelessness, foster care, TANF benefits (which the model "
        "computes by year), Kansas TANF whose payment is withheld, and a "
        "supplied is_head_start_categorically_eligible or one a reform "
        "changes, cover the whole year. The programs come from "
        "the lists that is_head_start_categorically_eligible reads. The formula "
        "reads SNAP and SSI in every month of the year, as the categorical "
        "eligibility does, and reported receipt in every month while it "
        "calculates nothing in the year: no formula in effect, adds, subtracts "
        "or defined_for. Where a reform gives reported receipt a formula in the "
        "year, adds, subtracts or a defined_for, the formula reads it for the "
        "year, from December as the categorical eligibility does, and counts it "
        "as covering the year. A formula that starts after the year leaves its "
        "months as they are. Head Start and Early Head Start take the whole "
        "year without reading these months when a caller supplies, or a reform "
        "changes, their own final eligibility. Supplied months take precedence "
        "over categorical eligibility, supplied or not. Where the model does "
        "not calculate the months, as for a neutralized variable, they default "
        "to twelve."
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
        # A categorical eligibility a reform changes names no month.
        if reform_changed_variable(
            simulation.tax_benefit_system,
            "is_head_start_categorically_eligible",
            period,
        ):
            return full_year
        # A branch that supplies an input drops only the values calculated
        # after the input was first calculated or stored, and testing for an
        # input calculates nothing. So calculate the categorical eligibility
        # before testing for it.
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
            # CalWORKs receipt covers the year. Withheld FANF counts below
            # from the first eligible month, even without take-up.
            | (
                (person.household("state_code", period) == StateCode.CA)
                & person.spm_unit("is_tanf_recipient_paid_or_withheld", period)
            )
            # So does Arizona's aid that is too small to be paid.
            | person.spm_unit("az_tanf_withheld_aid", period)
            | person("is_head_start_income_eligible", period)
            | person.household("is_homeless", period)
            | person("was_in_foster_care", period)
            # Kansas TANF without cash covers the year, as TANF benefits do.
            | any_month(person.spm_unit, period, ["ks_tanf_payment_withheld"])
        )
        # Programs the model measures by year cover the year, and so does
        # reported receipt that calculates in the year: Core reads it for
        # the year from December, and reading every month would calculate
        # months main never reads. Test each program on its own, so that one
        # program's negative amount cannot hide another's positive one.
        monthly_programs = []
        for program in HEAD_START_ASSISTANCE_AMOUNTS + HEAD_START_REPORTED_ASSISTANCE:
            variable = person.entity.get_variable(program, check_existence=True)
            if reads_each_month(variable, period):
                monthly_programs.append(program)
            else:
                whole_year = whole_year | (add(person.spm_unit, period, [program]) > 0)
        if whole_year.all():
            return full_year
        # Count from the first month with any monthly assistance.
        months = np.zeros(person.count, dtype=int)
        for index, month in enumerate(period.get_subperiods(MONTH)):
            assisted = (
                person.spm_unit("tanf_grant_withheld", month)
                | head_start_fanf_eligible(person, month, parameters)
                | head_start_de_tanf_recipient(person, month, parameters)
            )
            for program in monthly_programs:
                assisted = assisted | (add(person.spm_unit, month, [program]) > 0)
            months = where((months == 0) & assisted, MONTHS_IN_YEAR - index, months)
        # Categorical eligibility needs a positive total across the programs
        # or a qualifying flag, so the loop finds a first month for
        # every family that qualifies through them. A family it finds none for
        # keeps the year.
        return where(whole_year | (months == 0), MONTHS_IN_YEAR, months)
