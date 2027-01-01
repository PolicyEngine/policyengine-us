from policyengine_us.model_api import *
from policyengine_us.variables.gov.local.ca._relief_cases import (
    case_ceiling,
    monthly_cash,
    studies_full_time,
)


class ca_smc_general_assistance_separate_cases(Variable):
    value_type = float
    entity = SPMUnit
    unit = USD
    label = "San Mateo County General Assistance ceiling for separate cases"
    definition_period = MONTH
    defined_for = "in_smc"
    reference = "https://www.smcgov.org/media/153295/download?inline=#page=2"

    def formula_2025(spm_unit, period, parameters):
        person = spm_unit.members
        eligible = person("ca_smc_general_assistance_eligible_person", period)
        claims = eligible & ~studies_full_time(person, period)
        p = parameters(period).gov.local.ca.smc.general_assistance.income
        earned = monthly_cash(person, period, p.earned_sources)
        income = (
            monthly_cash(person, period, p.sources)
            + monthly_cash(person, period, p.other_sources)
            - earned * p.earned_income_deduction_rate
        )
        single = person.spm_unit("ca_smc_general_assistance_payment_standard", period)
        exempt = (
            (person("ssi", period) > 0)
            | person("receives_ssi", period)
            | person("ca_capi_eligible_person", period.this_year)
        )
        available = where(exempt, 0, income)
        return case_ceiling(
            person, period, claims, income, single, 2 * single, available
        )
