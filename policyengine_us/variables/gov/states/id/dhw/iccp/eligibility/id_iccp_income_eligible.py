from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.hhs_smi import smi
from policyengine_us.variables.gov.hhs.tax_unit_fpg import fpg
from policyengine_us.variables.gov.states.md.msde.ccs.md_ccs_countable_income import (
    reported_amount,
)
from policyengine_us.variables.gov.states.id.dhw.iccp.income.id_iccp_countable_income import (
    iccp_income,
    stored_dollars,
)


def with_override(unit, name, period, default, applicable=True, multiplier=1):
    if not has_input_for_period(unit.simulation, name, period):
        return default
    # A supplied array can contain both explicit zeros and omitted units.
    _, supplied = reported_amount(unit, name, period)
    amount = stored_dollars(unit(name, period))
    return where(applicable & supplied, amount * multiplier, default)


class id_iccp_income_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    definition_period = MONTH
    label = "Income eligible for the Idaho Child Care Program"
    defined_for = StateCode.ID
    reference = (
        "https://adminrules.idaho.gov/rules/current/16/160612.pdf#page=7",
        "https://healthandwelfare.idaho.gov/services-programs/children-families/apply-child-care",
    )

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.id.dhw.iccp.income
        countable_income = spm_unit("id_iccp_countable_income", period)
        enrolled = spm_unit("id_iccp_enrolled", period)
        initial_limit = spm_unit("id_iccp_fpg", period) * p.fpl_rate.initial_eligibility
        # The department's table rounds each limit up to a whole dollar. Round
        # to cents first so floating-point noise can't push a whole-dollar limit
        # up by one.
        # Until March 2017 income had to be less than the limit. That test rounds
        # to a tenth of a cent, which stops floating-point noise from passing a
        # family exactly at the limit.
        meets_initial_limit = where(
            p.income_at_limit_qualifies,
            countable_income <= np.ceil(np.round(initial_limit, 2)),
            np.round(countable_income, 3) < np.round(initial_limit, 3),
        )
        size = spm_unit("id_iccp_family_size", period)
        state = spm_unit.household("state_code_str", period.this_year)
        continuing_rate = p.smi_rate.continuing
        benefit_month_limit = (
            smi(size, state, period, parameters) * continuing_rate / MONTHS_IN_YEAR
        )
        # Match countable income's precision so income at the limit remains eligible.
        january = spm_unit("hhs_smi", period)
        adjusted = smi(size, state, period.this_year, parameters) / MONTHS_IN_YEAR
        annual_basis = where(
            size == spm_unit("spm_unit_size", period.this_year),
            january,
            adjusted.astype(january.dtype),
        )
        continuing_limit = where(
            p.use_benefit_month_smi,
            benefit_month_limit.astype(countable_income.dtype),
            annual_basis * continuing_rate,
        )
        return where(
            enrolled, countable_income <= continuing_limit, meets_initial_limit
        )

    def formula_2025_07_01(spm_unit, period, parameters):
        p = parameters(period).gov.states.id.dhw.iccp.income
        year = period.this_year
        size = spm_unit("id_iccp_family_size", period)
        unchanged = size == spm_unit("spm_unit_size", year)
        income = with_override(
            spm_unit,
            "id_iccp_countable_income",
            period,
            iccp_income(spm_unit, period, parameters),
            multiplier=MONTHS_IN_YEAR,
        )

        state_group = spm_unit.household("state_group_str", year)
        guideline = fpg(size, state_group, period, parameters, year_lag=p.fpg_year_lag)
        if p.fpg_year_lag == 0:
            guideline = with_override(
                spm_unit, "spm_unit_fpg", year, guideline, unchanged
            )
        monthly_guideline = with_override(
            spm_unit, "id_iccp_fpg", period, guideline / MONTHS_IN_YEAR
        )
        initial = np.ceil(
            np.round(monthly_guideline * p.fpl_rate.initial_eligibility, 2)
        )

        state = spm_unit.household("state_code_str", year)
        if p.use_benefit_month_smi:
            median = smi(size, state, period, parameters)
        else:
            median = with_override(
                spm_unit, "hhs_smi", year, smi(size, state, year, parameters), unchanged
            )
        continuing = median * p.smi_rate.continuing
        limit = where(
            spm_unit("id_iccp_enrolled", period), continuing, initial * MONTHS_IN_YEAR
        )
        # Two percentage factors on whole dollars can yield ten-thousandths
        # of a dollar. Keep those fractions through the inclusive comparison.
        return np.rint(income * 10_000) <= np.rint(limit * 10_000)
