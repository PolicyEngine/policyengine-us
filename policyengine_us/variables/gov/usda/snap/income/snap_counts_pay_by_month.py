from policyengine_us.model_api import *
from policyengine_us.tools.general import has_input_for_period
from policyengine_us.tools.parameters import FIRST_MODELED_YEAR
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


def counted_pay(person, period, variable, average):
    """Replace the average only for a complete series in a qualifying unit."""
    by_month = person.spm_unit("snap_counts_pay_by_month", period.this_year)
    if not np.any(by_month):
        return average
    entered = entered_pay(person, period.this_year, variable)
    return where(by_month & entered, person(variable, period), average)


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

        # SNAP averages a teacher's yearly contract, 273.10(c)(3)(ii). Beside a
        # refugee grant, a left-out student's pay can't fill the unpaid summer.
        counted = True
        grant = add(spm_unit, period, ["wa_rca"]) > 0
        if np.any(grant):
            left_out = left_out_students(person, period, parameters)
            counted = ~(spm_unit.project(grant) & left_out)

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
            adult = counted & (person("age_in_month", month) >= 18)
            eligible &= spm_unit.sum(adult * pay) > 0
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
        return eligible & (add(spm_unit, period, paid) == 0)
