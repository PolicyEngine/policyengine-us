from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.de.dhss.tanf.eligibility._pregnancy_budget import (
    need_for_family_size,
    uses_due_month_couple_budget,
)


class de_tanf_gross_income_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Delaware TANF gross income eligible"
    definition_period = MONTH
    reference = "https://archive.regulations.delaware.gov/AdminCode/title16/Department%20of%20Health%20and%20Social%20Services/Division%20of%20Social%20Services/Delaware%20Social%20Services%20Manual/4000.pdf#page=18"
    defined_for = StateCode.DE

    def formula(spm_unit, period, parameters):
        # Per DSSM 4008: Gross income <= 185% of Standard of Need
        standard_of_need = spm_unit("de_tanf_standard_of_need", period)
        p = parameters(period).gov.states.de.dhss.tanf.income
        gross_income_limit = standard_of_need * p.gross_limit

        gross_income = spm_unit("de_tanf_gross_income", period)

        eligible = gross_income <= gross_income_limit
        due_month_couple = uses_due_month_couple_budget(spm_unit, period)
        if due_month_couple.any():
            three_person_need = need_for_family_size(spm_unit, period, parameters, 3)
            eligible = where(
                due_month_couple,
                gross_income < three_person_need * p.gross_limit,
                eligible,
            )
        return eligible
