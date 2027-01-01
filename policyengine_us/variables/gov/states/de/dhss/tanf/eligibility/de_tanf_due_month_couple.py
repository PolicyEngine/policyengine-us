from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.de.dhss.tanf.eligibility.de_tanf_is_assistance_unit_member import (
    is_unit_member,
    on_ssi,
)
from policyengine_us.variables.gov.states.de.dhss.tanf.income.earned.de_tanf_earned_income_disregard_month import (
    received_tanf,
)


class de_tanf_due_month_couple(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Delaware TANF due-month application with the unborn child's father"
    definition_period = MONTH
    defined_for = StateCode.DE
    reference = "https://archive.regulations.delaware.gov/AdminCode/title16/Department%20of%20Health%20and%20Social%20Services/Division%20of%20Social%20Services/Delaware%20Social%20Services%20Manual/4000.pdf#page=18"

    # The first month with a stored month of pregnancy.
    def formula_2011_10(spm_unit, period, parameters):
        person = spm_unit.members
        father = person("de_tanf_is_unborn_child_father", period)
        pair = (spm_unit.nb_persons() == 2) & (spm_unit.sum(father) == 1)
        if not np.any(pair):
            return pair

        p = parameters(period).gov.states.de.dhss.tanf
        due_month = p.eligibility.pregnancy_month
        pregnant = person("is_pregnant", period.this_year)
        month = person("current_pregnancy_month", period)
        previous = person("current_pregnancy_month", period.offset(-1, MONTH))
        # A carried ninth month must not start a second due-month budget.
        due = pregnant & (month == due_month) & (previous != due_month)
        # DSSM 3028.1: a mother who gets SSI is outside the unit and has no budget,
        # also when the father's income makes everybody count.
        is_member = is_unit_member(person, period, parameters) & ~on_ssi(person, period)
        applicant = spm_unit.any(due & ~father & is_member)
        return pair & applicant & ~received_tanf(spm_unit, period)
