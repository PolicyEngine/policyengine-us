from policyengine_us.model_api import *
from policyengine_us.tools.general import has_input_for_period
from policyengine_us.tools.parameters import FIRST_MODELED_YEAR
from policyengine_us.variables.gov.usda.snap.eligibility._tanf_cash_this_month import (
    TANF_CASE_MEMBER,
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


def counted_pay(person, period, variable, average):
    """Replace the average only for a complete series in a qualifying unit."""
    by_month = person.spm_unit("snap_counts_pay_by_month", period.this_year)
    if not np.any(by_month):
        return average
    entered = entered_pay(person, period.this_year, variable)
    return where(by_month & entered, person(variable, period), average)


def pay_is_outside_tanf_case(spm_unit, year, entered):
    """Whether a state's TANF case has members and none of them entered pay by month.

    The grant in these states goes to a list of members, so the pay of somebody who
    is on it in no month can count in its month beside the yearly grant.
    """
    person = spm_unit.members
    state = spm_unit.household("state_code_str", year)
    outside = np.zeros(spm_unit.count, dtype=bool)
    for code, case_member in TANF_CASE_MEMBER.items():
        here = state == code
        if here.any():
            months = year.get_subperiods(MONTH)
            member = np.any([person(case_member, month) for month in months], axis=0)
            paid_member = spm_unit.any(member & entered)
            outside = outside | (here & spm_unit.any(member) & ~paid_member)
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
        eligible &= ~spm_unit.any(entered & missing)

        # SSI, cash aid and the three-month time limit still use yearly inputs.
        # For an NJ parent and child in 2024, missing nine $425 grants would
        # give $4,818 instead of $4,203, farther off than the yearly $4,065.
        eligible &= ~spm_unit.any(person("is_ssi_aged_blind_disabled", period))
        for month in period.get_subperiods(MONTH):
            # A zero annual grant can hide receipt in low-pay months.
            eligible &= ~spm_unit("receives_tanf", month)
            eligible &= ~spm_unit("is_tanf_enrolled", month)
            salary = person("monthly_employment_income", month)
            unemployment = person("monthly_unemployment_compensation", month)
            eligible &= ~spm_unit.any(
                participant & ((salary >= 0) | (unemployment >= 0))
            )
            pay = where(wages, salary, annual_wages / MONTHS_IN_YEAR) + where(
                benefits, unemployment, annual_benefits / MONTHS_IN_YEAR
            )
            adult = person("age_in_month", month) >= 18
            eligible &= spm_unit.sum(adult * pay) > 0
        sources = parameters(period).gov.usda.snap.income.sources.unearned_spm_unit
        # Whether a refugee grant is paid is all that matters here. The part
        # that SNAP counts depends on who is in the SNAP household, which can
        # depend on pay and so on this answer.
        paid = [
            "wa_rca" if source == "wa_rca_countable_for_snap" else source
            for source in sources
        ]
        besides_tanf = [source for source in paid if source != "snap_countable_tanf"]
        aid = where(
            pay_is_outside_tanf_case(spm_unit, period, entered),
            add(spm_unit, period, besides_tanf),
            add(spm_unit, period, paid),
        )
        return eligible & (aid == 0)
