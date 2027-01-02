from policyengine_us.model_api import *
from policyengine_us.tools.general import has_input_for_period
from policyengine_us.tools.parameters import FIRST_MODELED_YEAR
from policyengine_us.variables.gov.usda.snap.eligibility._tanf_cash_this_month import (
    TANF_CASE_MEMBER,
    grant_follows_monthly_pay,
)
from policyengine_us.variables.gov.usda.snap.income.wa_rca_for_possible_snap_member import (
    left_out_students,
)


def entered_pay(person, year, variable):
    """Require an explicit nonnegative amount each month, ignoring carryover."""
    months = year.get_subperiods(MONTH)
    if not all(has_input_for_period(person.simulation, variable, m) for m in months):
        return np.zeros(person.count, dtype=bool)
    # The input flag covers the whole array. Another person's December
    # entry can leave this person's November amount carried into December.
    amounts = np.asarray([person(variable, m) for m in months], dtype=np.float64)
    annual_variable = (
        "employment_income"
        if variable == "monthly_employment_income"
        else "total_unemployment_compensation"
    )
    annual = np.asarray(person(annual_variable, year), dtype=np.float64)
    # Allow a dollar for rounding when reconciling each person's total.
    difference = np.rint(amounts.sum(axis=0) * 100) - np.rint(annual * 100)
    return np.all(amounts >= 0, axis=0) & (np.abs(difference) <= 100)


def alone_with_ssi_by_month(person, year):
    """People alone in their unit whose pay SSI counts in the months received.

    Entered SSI can be a yearly average, so it keeps the average of the pay.
    """
    alone = person.spm_unit.nb_persons() == 1
    result = alone & person("ssi_counts_pay_by_month", year)
    if not np.any(result):
        return result
    takes_up = person("takes_up_ssi_if_eligible", year)
    for month in year.get_subperiods(MONTH):
        calculated = person("ssi_if_takes_up", month) * takes_up
        result = result & (np.abs(person("ssi", month) - calculated) < 0.01)
    return result


def counted_pay(person, period, variable, average):
    """Use complete monthly entries in qualifying units.

    For people alone with monthly SSI, snap_counts_pay_by_month itself
    stays false. Their pay follows SSI here.
    """
    year = period.this_year
    by_month = person.spm_unit(
        "snap_counts_pay_by_month", year
    ) | alone_with_ssi_by_month(person, year)
    if not np.any(by_month):
        return average
    entered = entered_pay(person, period.this_year, variable)
    return where(by_month & entered, person(variable, period), average)


def pa_grant_rests_on_entered_pay(spm_unit, year, wages):
    """Whether each month's Pennsylvania grant comes from the pay SNAP would count.

    Grant and pay then belong to the same month, so SNAP can count both there.
    An entered grant, or one from other pay, doesn't show that.
    """
    pennsylvania = spm_unit.household("state_code", year) == StateCode.PA
    simulation = spm_unit.simulation
    months = year.get_subperiods(MONTH)
    entered = any(
        has_input_for_period(simulation, name, year)
        for name in ("tanf", "tanf_if_takes_up")
    ) or any(has_input_for_period(simulation, "pa_tanf", month) for month in months)
    if entered or not pennsylvania.any():
        return np.zeros(spm_unit.count, dtype=bool)

    person = spm_unit.members
    annual = np.asarray(person("employment_income", year), dtype=np.float64)
    rests = pennsylvania & ~spm_unit.any(
        person("total_unemployment_compensation", year) > 0
    )
    for month in months:
        entry = np.asarray(person("monthly_employment_income", month), dtype=np.float64)
        pay = where(wages, entry, annual / MONTHS_IN_YEAR)
        grant_pay = np.asarray(
            person("tanf_gross_earned_income", month), dtype=np.float64
        )
        rests &= ~spm_unit.any(np.rint(pay * 100) != np.rint(grant_pay * 100))
        # Receipt reported in a month without a calculated grant leaves the
        # amount of that grant open.
        receives = spm_unit("receives_tanf", month) | spm_unit(
            "is_tanf_enrolled", month
        )
        rests &= ~receives | spm_unit("pa_tanf_eligible", month)
    return rests


def pay_is_outside_tanf_case(spm_unit, year, entered):
    """Whether somebody outside a state's TANF case entered pay by month and no member did.

    The grant in these states goes to a list of members, so the pay of somebody who
    is on it in no month can count in its month beside the yearly grant. But the
    pay of a member's spouse lowers the grant too: Missouri and Mississippi deem a
    stepparent's pay to the case (DSS Manual 0210.005.45, MDHS TANF Policy Manual page
    6104). Where only such a spouse entered pay by month, the year's average stays.
    """
    person = spm_unit.members
    state = spm_unit.household("state_code_str", year)
    outside = np.zeros(spm_unit.count, dtype=bool)
    for code, case_member in TANF_CASE_MEMBER.items():
        here = state == code
        if here.any():
            months = year.get_subperiods(MONTH)
            member = np.any([person(case_member, month) for month in months], axis=0)
            member_or_spouse = person.marital_unit.any(member)
            paid_member = spm_unit.any(member & entered)
            paid_other = spm_unit.any(~member_or_spouse & entered)
            outside = outside | (
                here & spm_unit.any(member) & ~paid_member & paid_other
            )
    return outside


class snap_counts_pay_by_month(Variable):
    value_type = bool
    entity = SPMUnit
    definition_period = YEAR
    label = "SNAP counts wages and unemployment pay in the months received"
    reference = "https://www.ecfr.gov/current/title-7/section-273.10#p-273.10(c)(2)(i)"

    def formula(spm_unit, period, parameters):
        # The cash aid check reaches child_care_subsidy_programs, whose
        # first value is backdated only to the first modeled year.
        if period.start.year < FIRST_MODELED_YEAR:
            return False

        person = spm_unit.members
        wages = entered_pay(person, period, "monthly_employment_income")
        benefits = entered_pay(person, period, "monthly_unemployment_compensation")
        entered = wages | benefits
        eligible = spm_unit.any(entered)
        if not np.any(eligible):
            return eligible

        annual_wages = person("employment_income", period)
        annual_benefits = person("total_unemployment_compensation", period)
        missing = (~wages & (annual_wages > 0)) | (~benefits & (annual_benefits > 0))
        participant = person("is_federal_work_study_participant", period)
        rests = pa_grant_rests_on_entered_pay(spm_unit, period, wages)
        eligible &= ~spm_unit.any(entered & missing)

        # SNAP averages a teacher's yearly contract, 273.10(c)(3)(ii). Beside a
        # refugee grant, a left-out student's pay can't fill the unpaid summer.
        counted = True
        grant = add(spm_unit, period, ["wa_rca"]) > 0
        if np.any(grant):
            left_out = left_out_students(person, period, parameters)
            counted = ~(spm_unit.project(grant) & left_out)

        # A month without pay can have a grant instead. Only relax the
        # yearly checks when TANF counts the same entered pay as SNAP.
        monthly = grant_follows_monthly_pay(spm_unit, period, parameters)
        if monthly.any():
            other_pay = (wages & (annual_wages > 0)) | (
                benefits & (annual_benefits > 0)
            )
            monthly &= ~spm_unit.any(
                other_pay & ~person("tanf_counts_pay_by_month", period)
            )
        rests |= monthly
        eligible &= ~spm_unit.any(person("is_ssi_aged_blind_disabled", period))
        for month in period.get_subperiods(MONTH):
            # A zero annual grant can hide receipt in low-pay months.
            eligible &= rests | ~spm_unit("receives_tanf", month)
            eligible &= rests | ~spm_unit("is_tanf_enrolled", month)
            salary = person("monthly_employment_income", month)
            unemployment = person("monthly_unemployment_compensation", month)
            eligible &= ~spm_unit.any(
                participant & ((salary >= 0) | (unemployment >= 0))
            )
            pay = where(wages, salary, annual_wages / MONTHS_IN_YEAR) + where(
                benefits, unemployment, annual_benefits / MONTHS_IN_YEAR
            )
            adult = counted & (person("age_in_month", month) >= 18)
            eligible &= monthly | (spm_unit.sum(adult * pay) > 0)
        sources = parameters(period).gov.usda.snap.income.sources.unearned_spm_unit
        # Whether a refugee grant is paid to somebody whom SNAP may count is
        # all that matters here. The part that SNAP counts depends on who is
        # in the SNAP household, which can depend on pay and so on this answer.
        paid = [
            "wa_rca_for_possible_snap_member"
            if source == "wa_rca_countable_for_snap"
            else source
            for source in sources
        ]
        grant = [source for source in paid if source == "snap_countable_tanf"]
        other = [source for source in paid if source != "snap_countable_tanf"]
        no_grant = add(spm_unit, period, grant) == 0
        no_other_aid = add(spm_unit, period, other) == 0
        outside_case = pay_is_outside_tanf_case(spm_unit, period, entered)
        return eligible & no_other_aid & (rests | outside_case | no_grant)
