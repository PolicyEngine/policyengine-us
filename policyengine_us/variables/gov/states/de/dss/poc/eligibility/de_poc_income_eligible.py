from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.hhs_smi import smi
from policyengine_us.variables.gov.hhs.tax_unit_fpg import fpg
from policyengine_us.variables.gov.states.de.dss.poc.de_poc_countable_income import (
    countable_sources,
    entered_values,
    income_period,
    monthly_fpg,
    outside_adults,
)


def _source_cents(person, source, when):
    amounts = person(source, when).astype(np.float64)
    # Above the float32 cent range, use the original cents when the entered
    # number still maps to the stored value (e.g. 148,514.04 rounds to .046875).
    wide = np.spacing(np.abs(amounts).astype(np.float32)) > 0.01
    if np.any(wide):
        values = entered_values(person, source, when)
        if values is not None:
            for i in np.flatnonzero(wide):
                value = values[i]
                if isinstance(value, (float, int)) and np.float32(value) == amounts[i]:
                    amounts[i] = value
    return np.rint(amounts * 100)


def _within_limit(spm_unit, period, p, annual_limit):
    # Remove binary noise in the limit before discarding sub-cent fractions.
    if has_input_for_period(spm_unit.simulation, "de_poc_countable_income", period):
        monthly = spm_unit("de_poc_countable_income", period).astype(np.float64)
        monthly_limit = annual_limit / MONTHS_IN_YEAR
        return np.rint(monthly * 100) <= np.floor(np.round(monthly_limit * 100, 8))

    person = spm_unit.members
    total = np.zeros(person.count, dtype=np.float64)
    for source, included in countable_sources(spm_unit, period, p):
        when = income_period(person, source, period)
        cents = where(included, _source_cents(person, source, when), 0)
        total += cents * MONTHS_IN_YEAR if when.unit == MONTH else cents
    return spm_unit.sum(total) <= np.floor(np.round(annual_limit * 100, 8))


class de_poc_income_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Eligible for Delaware Purchase of Care based on income"
    definition_period = MONTH
    defined_for = StateCode.DE
    reference = (
        "https://regulations.delaware.gov/AdminCode/title16/Department%20of%20Health%20and%20Social%20Services/Division%20of%20Social%20Services/11003.shtml",
        "https://legis.delaware.gov/SessionLaws/Chapter/GetPdfDocument?fileAttachmentId=657814#page=184",
        "https://dhss.delaware.gov/dss/division-of-social-services/child-care-assistance/",
        "https://www.ecfr.gov/current/title-45/section-98.20#p-98.20(a)(2)(i)",
        "https://www.ecfr.gov/current/title-45/section-98.21#p-98.21(a)(1)(i)",
    )

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.de.dss.poc.income
        countable_income = spm_unit("de_poc_countable_income", period)
        enrolled = spm_unit("de_poc_enrolled", period)
        fpl_rate = where(
            enrolled, p.fpl_rate.redetermination, p.fpl_rate.initial_eligibility
        )
        excluded = outside_adults(spm_unit, period, p.countable_income)
        fpl_limit = monthly_fpg(spm_unit, period, parameters, excluded) * fpl_rate
        median = spm_unit("hhs_smi", period)
        if np.any(excluded):
            year = period.this_year
            size = spm_unit("spm_unit_size", year) - excluded
            state = spm_unit.household("state_code_str", year)
            adjusted = smi(size, state, year, parameters).astype(np.float32)
            median = where(excluded > 0, adjusted / MONTHS_IN_YEAR, median)
        smi_limit = median * p.smi_rate
        return countable_income <= min_(fpl_limit, smi_limit)

    def formula_2026_10_01(spm_unit, period, parameters):
        p = parameters(period).gov.states.de.dss.poc.income
        excluded = outside_adults(spm_unit, period, p.countable_income)
        size = spm_unit("spm_unit_size", period.this_year) - excluded

        # The October income table uses the poverty guidelines for that year
        # through September. Round the base and per-person increment separately.
        year_lag = int(period.start.month < p.fpg.update_month)
        guideline_year = period.this_year.offset(-year_lag)
        table_size = min_(size, p.fpg.table_size)
        extra_people = max_(size - p.fpg.table_size, 0)
        state_group = spm_unit.household("state_group_str", period.this_year)
        annual_guideline = fpg(table_size, state_group, guideline_year, parameters)
        annual_increment = parameters(guideline_year).gov.hhs.fpg.additional_person[
            state_group
        ]
        monthly_guideline = np.ceil(annual_guideline / MONTHS_IN_YEAR)
        monthly_guideline += extra_people * np.ceil(annual_increment / MONTHS_IN_YEAR)
        enrolled = spm_unit("de_poc_enrolled", period)
        at_redetermination = spm_unit("de_poc_at_redetermination", period)
        fpl_rate = where(
            at_redetermination,
            p.fpl_rate.redetermination,
            p.fpl_rate.initial_eligibility,
        )
        fpl_limit = np.floor(monthly_guideline * fpl_rate + 0.5)

        state = spm_unit.household("state_code_str", period.this_year)
        smi_limit = smi(size, state, period, parameters) * p.smi_rate
        annual_fpl_limit = fpl_limit * MONTHS_IN_YEAR
        during_authorization = enrolled & ~at_redetermination
        income_limit = where(
            during_authorization, smi_limit, min_(annual_fpl_limit, smi_limit)
        )
        return _within_limit(spm_unit, period, p.countable_income, income_limit)
