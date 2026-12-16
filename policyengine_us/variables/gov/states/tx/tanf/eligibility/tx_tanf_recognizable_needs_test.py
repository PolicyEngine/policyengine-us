from policyengine_us.model_api import *
from policyengine_us.tools.period_branch import has_input


class tx_tanf_recognizable_needs_test(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Meets Texas TANF recognizable needs test"
    definition_period = MONTH
    reference = (
        "https://fhb.hhs.texas.gov/handbooks/texas-works-handbook/a-1340-income-limits#A1341",
        "https://fhb.hhs.texas.gov/handbooks/texas-works-handbook/a-1420-types-deductions#A1425.2",
    )
    defined_for = StateCode.TX

    def formula(spm_unit, period, parameters):
        budgetary_needs = spm_unit("tx_tanf_budgetary_needs", period)
        countable_income = spm_unit("tx_tanf_countable_income", period)
        p = parameters(period).gov.states.tx.tanf

        if "part_a_applicant_fraction" in p.income.disregards:
            # Honor supplied values along the countable-income calculation.
            supplied_countable_income = any(
                has_input(spm_unit.simulation, variable, period)
                for variable in (
                    "tx_tanf_countable_income",
                    "tx_tanf_countable_earned_income",
                    "tx_tanf_earned_income_after_disregard_person",
                )
            )
            if not supplied_countable_income:
                part_a_earnings = spm_unit(
                    "tx_tanf_part_a_earned_income_after_disregard_person", period
                )
                dependent_care = spm_unit("tx_tanf_dependent_care_deduction", period)
                unearned_income = spm_unit("tx_tanf_countable_unearned_income", period)
                part_a_income = (
                    max_(part_a_earnings - dependent_care, 0) + unearned_income
                )
                is_enrolled = spm_unit("is_tanf_enrolled", period)
                countable_income = where(is_enrolled, countable_income, part_a_income)

        recognizable_needs = budgetary_needs * p.needs_standard.recognizable_needs.rate
        return countable_income < recognizable_needs
