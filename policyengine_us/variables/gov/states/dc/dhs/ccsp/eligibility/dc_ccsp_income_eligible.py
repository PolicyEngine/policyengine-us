from policyengine_us.model_api import *
from policyengine_us.tools.general import has_input_for_period
from policyengine_us.variables.gov.hhs.hhs_smi import smi
from policyengine_us.variables.gov.states.dc.dhs.ccsp.dc_ccsp_countable_income import (
    adjusted_standards,
)
from policyengine_us.variables.gov.states.de.dss.poc.de_poc_countable_income import (
    reported,
)


class dc_ccsp_income_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Eligible for DC Child Care Subsidy Program (CCSP) due to income"
    definition_period = MONTH
    reference = "https://osse.dc.gov/sites/default/files/dc/sites/osse/publication/attachments/DC%20Child%20Care%20Subsidy%20Program%20Policy%20Manual.pdf#page=12"
    defined_for = StateCode.DC

    def formula(spm_unit, period, parameters):
        income = parameters(period).gov.states.dc.dhs.ccsp.income
        p = income.income_limit
        name = "dc_ccsp_countable_income"
        countable_income = spm_unit(name, period)
        if has_input_for_period(spm_unit.simulation, name, period):
            # Core stores zero for a family without an entry once another has one.
            countable_income = where(
                reported(spm_unit, name, period),
                countable_income,
                add(spm_unit, period, income.countable_income.sources),
            )
        fpg = spm_unit("spm_unit_fpg", period)
        median = spm_unit("hhs_smi", period)
        enrolled_in_ccsp = spm_unit("dc_ccsp_enrolled", period)
        new_applicants_income_limit = fpg * p.new_applicants_rate
        redetermination_income_limit = median * p.redetermination_rate
        income_limit = where(
            enrolled_in_ccsp,
            redetermination_income_limit,
            new_applicants_income_limit,
        )
        eligible = countable_income <= income_limit
        standards = adjusted_standards(spm_unit, period, parameters)
        if standards is None:
            return eligible
        changed, annual, guideline, size = standards
        year = period.this_year
        state = spm_unit.household("state_code_str", year)
        limit = where(
            enrolled_in_ccsp,
            smi(size, state, year, parameters) * p.redetermination_rate,
            guideline * p.new_applicants_rate,
        )
        return where(changed, annual <= limit, eligible)
