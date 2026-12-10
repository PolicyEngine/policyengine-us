from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ok.dhs.tanf.income.ok_tanf_countable_earned_income import (
    ordinary_countable_earned_income,
)


def _months_with_earnings_history(spm_unit, period, parameters):
    simulation = spm_unit.simulation
    sources = parameters(period).gov.hhs.tanf.cash.income.sources.earned
    annual_inputs = {
        year
        for name in sources
        for year in simulation.get_holder(name).get_input_periods(
            simulation.branch_name
        )
        if year.unit == YEAR and year.size == 1
    }
    monthly_inputs = {
        month
        for month in simulation.get_holder(
            "tanf_gross_earned_income"
        ).get_input_periods(simulation.branch_name)
        if month.unit == MONTH and month.size == 1
    }

    # Annual earnings are spread evenly over the months they cover.
    return sorted(
        month
        for month in monthly_inputs | {year.first_month for year in annual_inputs}
        if month.start <= period.start
        and parameters(month).gov.states.ok.dhs.tanf.income.disregard.duration
        and (
            month.offset(-1) in monthly_inputs
            or month.offset(-1).this_year in annual_inputs
        )
    )


def _passes_temporary_disregard_income_test(spm_unit, period, parameters, candidate):
    if not candidate.any():
        return candidate

    p = parameters(period).gov.states.ok.dhs.tanf.income.disregard
    gross_unearned = add(spm_unit, period, ["tanf_gross_unearned_income"])
    combined_income = (
        add(spm_unit, period, ["tanf_gross_earned_income"]) + gross_unearned
    )
    ordinary_countable = (
        ordinary_countable_earned_income(spm_unit, period, parameters)
        + gross_unearned
        - spm_unit("ok_tanf_dependent_care_deduction", period)
    )
    payment_standard = spm_unit("ok_tanf_payment_standard", period)
    return (
        candidate
        & (combined_income <= p.cap)
        & (ordinary_countable >= payment_standard)
    )


class ok_tanf_eid_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Eligible for Oklahoma TANF temporary earned income disregard"
    documentation = (
        "A job start is modeled as positive earnings after a month with zero "
        "earnings in the supplied history. Annual earnings are spread evenly "
        "over the year. Without earnings history, the ordinary deduction applies."
    )
    definition_period = MONTH
    reference = (
        # PDF pages 63, 65
        "https://acf.gov/sites/default/files/documents/ofa/13th_tanf_report_to_congress_final.pdf#page=65",
        "https://www.oklahoma.gov/content/dam/ok/en/okdhs/documents/okdhs-pdf-library/adult-and-family-services/OklahomaTANFPlan.pdf#page=15",
        "https://oklahoma.gov/content/dam/ok/en/omma/content/rulemaking-process/rules/Register_Volume-42_Issue-20.pdf#page=561",
    )
    defined_for = StateCode.OK

    def formula(spm_unit, period, parameters):
        gross_earned = add(spm_unit, period, ["tanf_gross_earned_income"])
        p = parameters(period).gov.states.ok.dhs.tanf.income
        return gross_earned <= p.disregard.cap

    def formula_2020_07_01(spm_unit, period, parameters):
        p = parameters(period).gov.states.ok.dhs.tanf.income.disregard
        person = spm_unit.members
        last_start = spm_unit.filled_array(-np.inf)
        for month in _months_with_earnings_history(spm_unit, period, parameters):
            prior = month.offset(-1)
            newly_earning = (person("tanf_gross_earned_income", prior) <= 0) & (
                person("ok_tanf_earned_income_after_work_expense_person", month) > 0
            )
            offset = (
                (month.start.year - period.start.year) * MONTHS_IN_YEAR
                + month.start.month
                - period.start.month
            )
            candidate = (
                (offset - last_start >= p.reapplication_months)
                & spm_unit.any(newly_earning)
                & spm_unit("is_tanf_enrolled", prior)
                & spm_unit("is_tanf_enrolled", month)
            )
            starts_disregard = _passes_temporary_disregard_income_test(
                spm_unit, month, parameters, candidate
            )
            last_start = where(starts_disregard, offset, last_start)

        candidate = (-last_start < p.duration) & spm_unit("is_tanf_enrolled", period)
        return _passes_temporary_disregard_income_test(
            spm_unit, period, parameters, candidate
        )
