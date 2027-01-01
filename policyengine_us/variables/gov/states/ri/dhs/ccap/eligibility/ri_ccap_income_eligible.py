from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ri.dhs.ccap.ri_ccap_countable_income import (
    family_amounts,
    family_roles,
    latest_entry,
    qualifying_worker,
)


class ri_ccap_income_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Eligible for Rhode Island CCAP based on income"
    definition_period = MONTH
    defined_for = StateCode.RI
    reference = "https://rules.sos.ri.gov/regulations/part/218-20-00-4#4.6.1"

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.ri.dhs.ccap
        rates = p.income.fpl_rate
        income, guideline = family_amounts(spm_unit, period, parameters)
        enrolled = latest_entry(spm_unit, "ri_ccap_enrolled", period)
        entry = where(
            qualifying_worker(spm_unit, period, p),
            rates.child_care_worker,
            rates.initial_eligibility,
        )
        # The dated limits are whole percentages. Retain fractional cents.
        percent = np.rint(where(enrolled, rates.transitional, entry) * 100)
        limit = guideline * percent
        person = spm_unit.members
        year = period.this_year
        parent, _, _, _ = family_roles(spm_unit, year, p)
        relies_on_study = spm_unit.any(
            parent
            & person("is_full_time_student", year)
            & (
                person("weekly_hours_worked", year)
                < p.activity_requirements.weekly_hours
            )
        )
        strict = p.income.student_strict_limit & ~enrolled & relies_on_study
        return where(strict, income * 100 < limit, income * 100 <= limit)
