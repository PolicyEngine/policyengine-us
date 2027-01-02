from policyengine_us.model_api import *
from policyengine_us.variables.gov.local.ca._relief_cases import (
    case_ceiling,
    monthly_cash,
    studies_full_time,
)
from policyengine_us.variables.gov.local.ca.scc.ga.ca_scc_general_assistance_living_arrangement import (
    CaSccGeneralAssistanceLivingArrangement,
)


class ca_scc_general_assistance_separate_cases(Variable):
    value_type = float
    entity = SPMUnit
    unit = USD
    definition_period = MONTH
    label = "Santa Clara County General Assistance ceiling for separate cases"
    defined_for = "in_scc"
    reference = "https://stgenssa.sccgov.org/debs/program_handbooks/general_assistance/assets/01Policy/Policy.htm"

    def formula_2025(spm_unit, period, parameters):
        person = spm_unit.members
        eligible = person("ca_scc_general_assistance_eligible_person", period)
        claims = eligible & ~studies_full_time(person, period)
        p = parameters(period).gov.local.ca.scc.general_assistance
        sources = p.countable_income
        earned = monthly_cash(person, period, sources.earned_sources)
        deductions = person(
            "ca_scc_general_assistance_earned_income_deductions", period
        )
        cash = (
            max_(earned - deductions, 0)
            + monthly_cash(person, period, sources.unearned_sources)
            + monthly_cash(person, period, sources.other_sources)
        )
        receives_ssi = (person("ssi", period) > 0) | person("receives_ssi", period)
        income = where(receives_ssi, 0, cash)
        arrangement = person.spm_unit(
            "ca_scc_general_assistance_living_arrangement", period
        )
        share = 1 - p.shared_housing.reduction[arrangement]
        facilities = [
            arrangement == CaSccGeneralAssistanceLivingArrangement.BOARD_AND_CARE,
            arrangement == CaSccGeneralAssistanceLivingArrangement.MEDICAL_INSTITUTION,
        ]
        amounts = [p.amount.board_and_care, p.amount.medical_institution]
        single = select(facilities, amounts, default=p.amount.single * share)
        couple = select(facilities, amounts, default=p.amount.married * share)
        return case_ceiling(person, period, claims, income, single, couple, income)
