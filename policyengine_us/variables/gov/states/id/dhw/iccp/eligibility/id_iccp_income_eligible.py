from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.id.dhw.iccp.eligibility.id_iccp_family_size import (
    iccp_guideline,
)
from policyengine_us.variables.gov.hhs.hhs_smi import smi


class id_iccp_income_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    definition_period = MONTH
    label = "Income eligible for the Idaho Child Care Program"
    defined_for = StateCode.ID
    reference = "https://adminrules.idaho.gov/rules/current/16/160612.pdf#page=7"

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.id.dhw.iccp.income
        countable_income = spm_unit("id_iccp_countable_income", period)
        enrolled = spm_unit("id_iccp_enrolled", period)
        size = spm_unit("id_iccp_family_size", period)
        group = spm_unit.household("state_group_str", period.this_year)
        initial_limit = (
            iccp_guideline(spm_unit, size, group, period, parameters)
            * p.fpl_rate.initial_eligibility
        )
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
        return countable_income <= where(enrolled, continuing_limit, initial_limit)
