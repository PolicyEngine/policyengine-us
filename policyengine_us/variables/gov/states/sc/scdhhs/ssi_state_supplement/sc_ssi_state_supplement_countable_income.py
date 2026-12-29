from policyengine_us.model_api import *
from policyengine_us.tools.sc_oss_inputs import oss_income_input
from policyengine_us.variables.gov.ssa.ssi.eligibility.income._apply_ssi_exclusions import (
    _apply_ssi_exclusions_monthly,
)


class sc_ssi_state_supplement_countable_income(Variable):
    value_type = float
    entity = Person
    definition_period = MONTH
    label = "South Carolina SSI State Supplement countable income excluding SSI"
    unit = USD
    reference = (
        "https://www.scstatehouse.gov/coderegs/Chapter%20126.pdf#page=29",
        "https://img1.scdhhs.gov/mppm/SCMPPM/Chapter_403.docx",
    )

    def formula(person, period, parameters):
        monthly = oss_income_input(
            person, "ssi_countable_income_monthly", period, parameters
        )
        if monthly is not None and np.all(monthly[1]):
            return monthly[0]

        annual = oss_income_input(
            person, "ssi_countable_income", period.this_year, parameters
        )
        if parameters(period).gov.abolitions.ssi_countable_income:
            annual = 0, True
        if annual is not None and np.all(annual[1]):
            income, _ = annual
            income = income / MONTHS_IN_YEAR
            if monthly is not None:
                supplied, mask = monthly
                income = where(mask, supplied, income)
            return income

        # MPPM 403.05 budgets each applicant's own income.
        # A marital amount belongs to the resident only outside a couple's
        # budget. All-zero months may be padding for another person's input.
        individual = ~person("ssi_couple_computation_applies", period)
        year = period.this_year
        earned_income = where(
            individual & (add(person, year, ["ssi_marital_earned_income"]) != 0),
            person("ssi_marital_earned_income", period),
            person("ssi_earned_income", period),
        )
        student_exclusion = person(
            "ssi_blind_or_disabled_working_student_exclusion_monthly", period
        )
        # MPPM 403.05.02 excludes in-kind support, Aid and Attendance,
        # recoupments and garnishments from the resident's own income.
        unearned_income = where(
            individual & (add(person, year, ["ssi_marital_unearned_income"]) != 0),
            person("ssi_marital_unearned_income", period),
            person("ssi_unearned_income", period),
        )
        va_aid = min_(
            max_(person("sc_ssi_state_supplement_va_aid_and_attendance", period), 0),
            max_(person("veterans_benefits", period), 0),
        )
        withheld = max_(
            person("sc_ssi_state_supplement_unearned_income_withheld", period), 0
        )
        unearned_income = unearned_income - min_(
            va_aid + withheld, max_(unearned_income, 0)
        )
        unearned_income += person(
            "ssi_unearned_income_deemed_from_ineligible_parent_monthly", period
        )
        income = _apply_ssi_exclusions_monthly(
            max_(earned_income - student_exclusion, 0),
            unearned_income,
            parameters,
            period,
        )
        if annual is not None:
            supplied, mask = annual
            income = where(mask, supplied / MONTHS_IN_YEAR, income)
        if monthly is not None:
            supplied, mask = monthly
            income = where(mask, supplied, income)
        return income
