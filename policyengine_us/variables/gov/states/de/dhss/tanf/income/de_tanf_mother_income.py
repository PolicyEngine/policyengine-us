from policyengine_us.model_api import *


def mother_income(spm_unit, period, parameters, earnings):
    """Her wages after the deductions, less care, and her other income (DSSM 4010)."""
    p = parameters(period).gov.states.de.dhss.tanf.income.deductions
    person = spm_unit.members
    mother = ~person("de_tanf_is_unborn_child_father", period)
    care = spm_unit("de_tanf_dependent_care_deduction", period)
    earned = max_(spm_unit.sum(mother * earnings) - care, 0)
    other = person("de_tanf_gross_unearned_income", period)
    support = person("child_support_received", period)
    disregard = min_(support, p.child_support)
    return earned + spm_unit.sum(mother * max_(other - disregard, 0))


class de_tanf_mother_income(Variable):
    value_type = float
    entity = SPMUnit
    unit = USD
    label = "Delaware TANF mother's budgetable income in the due month"
    definition_period = MONTH
    defined_for = "de_tanf_due_month_couple"
    reference = "https://archive.regulations.delaware.gov/AdminCode/title16/Department%20of%20Health%20and%20Social%20Services/Division%20of%20Social%20Services/Delaware%20Social%20Services%20Manual/4000.pdf#page=18"

    def formula(spm_unit, period, parameters):
        # DSSM 4008.1.1: the grant takes $90, $30 and a third off her wages.
        earnings = spm_unit.members("de_tanf_countable_earned_income_person", period)
        return mother_income(spm_unit, period, parameters, earnings)
