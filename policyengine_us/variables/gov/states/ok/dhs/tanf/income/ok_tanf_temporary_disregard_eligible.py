from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ok.dhs.tanf.income.ok_tanf_dependent_care_deduction import (
    earnings_after_care,
)
from policyengine_us.tools.general import has_input_for_period
from policyengine_us.variables.gov.states.ok.dhs.tanf.income.ok_tanf_countable_earned_income import (
    ordinary_countable_earned_income,
)
from policyengine_us.variables.gov.states.ok.dhs.tanf.income.ok_tanf_income_from_outside_case import (
    outside_income_beside,
)

# When one family enters a variable read by these helpers, Core reads a blank of
# another family as zero or false. So they judge each family by its own entries.


def _entered_enrollment(spm_unit, month):
    # False can be a blank, so true in either entry counts.
    enrolled = spm_unit.filled_array(False)
    for name in ("is_tanf_enrolled", "receives_tanf"):
        if has_input_for_period(spm_unit.simulation, name, month):
            enrolled = enrolled | spm_unit(name, month)
    return enrolled


def _entered_earnings(person, month, parameters):
    # Blank earnings count as zero, whether or not another family enters some.
    simulation = person.simulation
    year = month.this_year
    annual = person.filled_array(0.0)
    for source in parameters(month).gov.hhs.tanf.cash.income.sources.earned:
        if has_input_for_period(simulation, source, year):
            annual = annual + person(source, year)

    entered = person.filled_array(0.0)
    entered_in_year = person.filled_array(0.0)
    for each in year.get_subperiods(MONTH):
        if has_input_for_period(simulation, "tanf_gross_earned_income", each):
            amount = person("tanf_gross_earned_income", each)
            entered_in_year = entered_in_year + amount
            if each == month:
                entered = amount
    # A zero month is a blank if the person's annual earnings exceed what the
    # person enters by month, to a dollar a month. The annual earnings then count.
    blank = (entered == 0) & (annual - entered_in_year >= MONTHS_IN_YEAR)
    return where(blank, annual, entered)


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
    )


def _passes_temporary_disregard_income_test(spm_unit, period, parameters, candidate):
    if not candidate.any():
        return candidate

    # OAC 340:10-3-31.1(a)(2) caps the members' combined earned income.
    earned_income_within_cap = spm_unit("ok_tanf_eid_eligible", period)
    # OAC 340:10-3-31.1(a)(3): no disregard while the ordinary exemptions leave
    # the case eligible. This is ok_tanf_countable_income without the disregard.
    person = spm_unit.members
    member = person("ok_tanf_is_assistance_unit_member", period)
    unearned_income = spm_unit.sum(
        member * person("tanf_gross_unearned_income", period)
    )
    earned = ordinary_countable_earned_income(spm_unit, period, parameters)
    earned_after_care = earnings_after_care(spm_unit, period, earned)
    ordinary_countable = (
        earned_after_care
        + unearned_income
        + outside_income_beside(spm_unit, period, parameters, earned)
    )
    payment_standard = spm_unit("ok_tanf_payment_standard", period)
    return (
        candidate & earned_income_within_cap & (ordinary_countable >= payment_standard)
    )


class ok_tanf_temporary_disregard_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Eligible for Oklahoma TANF temporary earned income disregard"
    documentation = (
        "A job start is modeled as entered earnings after a month with none. "
        "The family's TANF must be entered for the month before the start, for "
        "the month of the start and for the month itself. Otherwise the ordinary "
        "deduction applies. Blank earnings count as zero, and annual earnings "
        "are spread evenly over the year."
    )
    definition_period = MONTH
    reference = (
        "https://www.law.cornell.edu/regulations/oklahoma/OAC-340-10-3-31.1",
        # PDF pages 63, 65
        "https://acf.gov/sites/default/files/documents/ofa/13th_tanf_report_to_congress_final.pdf#page=65",
        "https://www.oklahoma.gov/content/dam/ok/en/okdhs/documents/okdhs-pdf-library/adult-and-family-services/OklahomaTANFPlan.pdf#page=15",
        "https://oklahoma.gov/content/dam/ok/en/omma/content/rulemaking-process/rules/Register_Volume-42_Issue-20.pdf#page=561",
    )
    defined_for = StateCode.OK

    def formula_2020_07_01(spm_unit, period, parameters):
        p = parameters(period).gov.states.ok.dhs.tanf.income.disregard
        person = spm_unit.members
        last_start = spm_unit.filled_array(-np.inf)
        for month in _months_with_earnings_history(spm_unit, period, parameters):
            prior = month.offset(-1)
            enrolled = _entered_enrollment(spm_unit, prior) & _entered_enrollment(
                spm_unit, month
            )
            if not enrolled.any():
                continue
            # OAC 340:10-3-31.1(a)(1) leaves out people outside the case.
            newly_earning = (
                person("ok_tanf_is_assistance_unit_member", month)
                & (_entered_earnings(person, prior, parameters) <= 0)
                & (_entered_earnings(person, month, parameters) > 0)
                & (person("ok_tanf_earned_income_after_work_expense_person", month) > 0)
            )
            offset = (
                (month.start.year - period.start.year) * MONTHS_IN_YEAR
                + month.start.month
                - period.start.month
            )
            candidate = (
                (offset - last_start >= p.reapplication_months)
                & spm_unit.any(newly_earning)
                & enrolled
            )
            starts_disregard = _passes_temporary_disregard_income_test(
                spm_unit, month, parameters, candidate
            )
            last_start = where(starts_disregard, offset, last_start)

        candidate = (-last_start < p.duration) & _entered_enrollment(spm_unit, period)
        return _passes_temporary_disregard_income_test(
            spm_unit, period, parameters, candidate
        )
