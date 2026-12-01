from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.de.dhss.tanf.eligibility._pregnancy_budget import (
    mother_countable_income,
    need_for_family_size,
    uses_due_month_couple_budget,
)


class de_tanf(Variable):
    value_type = float
    entity = SPMUnit
    label = "Delaware TANF"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://archive.regulations.delaware.gov/AdminCode/title16/Department%20of%20Health%20and%20Social%20Services/Division%20of%20Social%20Services/Delaware%20Social%20Services%20Manual/4000.pdf#page=12",
    )
    defined_for = "de_tanf_eligible"

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.de.dhss.tanf
        countable_income = spm_unit("de_tanf_countable_income", period)
        standard_of_need = spm_unit("de_tanf_standard_of_need", period)
        payment_standard = spm_unit("de_tanf_payment_standard", period)

        due_month_couple = uses_due_month_couple_budget(spm_unit, period)
        if due_month_couple.any():
            # DSSM 4010 budgets only the mother when issuing the grant.
            countable_income = where(
                due_month_couple,
                mother_countable_income(spm_unit, period, parameters),
                countable_income,
            )
            standard_of_need = where(
                due_month_couple,
                need_for_family_size(spm_unit, period, parameters, 1),
                standard_of_need,
            )
            payment_standard = where(
                due_month_couple, p.payment_standard.amount["1"], payment_standard
            )

        deficit = max_(standard_of_need - countable_income, 0)
        grant = min_(deficit * p.benefit.deficit_rate, payment_standard)
        return where(grant >= p.benefit.minimum_grant, np.floor(grant), 0)
