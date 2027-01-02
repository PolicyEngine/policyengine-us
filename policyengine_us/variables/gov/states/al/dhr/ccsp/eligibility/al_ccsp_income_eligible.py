from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.hhs_smi import smi
from policyengine_us.variables.gov.states.al.dhr.ccsp.al_ccsp_countable_income import (
    annual_income_cents,
    assessed,
    family_size,
)


def protected_term(spm_unit, period):
    # 45 CFR 98.21 and plan §2.5.2. The last term starting before
    # the June 2026 change renews in May 2027.
    current = period.start.year * 100 + period.start.month
    if current < 202606:
        return False
    renewal = spm_unit("al_ccsp_renewal_month", period)
    month = renewal % 100
    return (
        (month >= 1)
        & (month <= MONTHS_IN_YEAR)
        & (current < renewal)
        & (renewal < 202706)
    )


def assessed_income_cents(spm_unit, period, parameters):
    reported = assessed(spm_unit, "al_ccsp_countable_income", period)
    if not np.any(reported):
        return annual_income_cents(spm_unit, period, parameters)
    monthly = spm_unit("al_ccsp_countable_income", period).astype(np.float64)
    income = np.rint(monthly * 100) * MONTHS_IN_YEAR
    if np.all(reported):
        return income
    return where(reported, income, annual_income_cents(spm_unit, period, parameters))


class al_ccsp_income_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Eligible for Alabama CCSP based on income"
    definition_period = MONTH
    defined_for = StateCode.AL
    reference = (
        "https://dhr.alabama.gov/wp-content/uploads/2023/04/2025-2027-CCDF-State-Plan-with-Approval-Letter.pdf#page=24",
        "https://dhr.alabama.gov/wp-content/uploads/2026/06/CHILD-CARE-FACT-SHEET-Jun2026-1.pdf#page=1",
        "https://www.ecfr.gov/current/title-45/subtitle-A/subchapter-C/part-98/subpart-C/section-98.21",
    )

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.al.dhr.ccsp.income.limit
        year = period.this_year
        income = assessed_income_cents(spm_unit, period, parameters)

        monthly_fpg = spm_unit("al_ccsp_fpg", period)
        enrolled = spm_unit("al_ccsp_enrolled", period)
        fpl_limit_ratio = where(
            enrolled,
            p.fpl_continuing,
            p.fpl_initial,
        )
        # The fact sheet prints each limit to the nearest dollar, with half a
        # dollar going up ($3,172.50 prints as $3,173). Round to cents first so
        # floating-point noise can't move a tie.
        fpl_limit = np.floor(np.round(monthly_fpg * fpl_limit_ratio, 2) + 0.5)
        fpl_eligible = income <= fpl_limit.astype(np.float64) * MONTHS_IN_YEAR * 100

        annual_smi = spm_unit("hhs_smi", year).astype(np.float64)
        size = family_size(spm_unit, period)
        supplied = assessed(spm_unit, "hhs_smi", year)
        if np.any(supplied):
            recalculate = np.logical_not(supplied)
        else:
            recalculate = size != spm_unit("spm_unit_size", year)
        if np.any(recalculate):
            state = spm_unit.household("state_code_str", year)
            annual_smi = where(
                recalculate, smi(size, state, year, parameters), annual_smi
            )
        smi_eligible = income <= np.rint(annual_smi * 100) * p.smi_cap

        protected = enrolled & protected_term(spm_unit, period)
        return (fpl_eligible | protected) & smi_eligible
