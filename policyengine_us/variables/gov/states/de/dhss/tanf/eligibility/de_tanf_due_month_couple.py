from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.de.dhss.tanf.eligibility.de_tanf_is_assistance_unit_member import (
    is_unit_member,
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

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        father = person("de_tanf_is_unborn_child_father", period)
        pair = (spm_unit.nb_persons() == 2) & (spm_unit.sum(father) == 1)
        # The pregnancy rule and the first modeled grant start in October 2011.
        if period.start < (2011, 10, 1) or not np.any(pair):
            return np.zeros(spm_unit.count, dtype=bool)

        # The budget is for two members of the assistance unit. Somebody whom the
        # unit leaves out isn't one, such as an SSI recipient (DSSM 3028.1).
        pair = pair & spm_unit.all(is_unit_member(person, period, parameters))
        p = parameters(period).gov.states.de.dhss.tanf
        due_month = p.eligibility.pregnancy_month
        pregnant = person("is_pregnant", period.this_year)
        month = person("current_pregnancy_month", period)
        previous = person("current_pregnancy_month", period.offset(-1, MONTH))
        # A carried ninth month must not start a second due-month budget.
        due = pregnant & (month == due_month) & (previous != due_month)
        return pair & spm_unit.any(due & ~father) & ~received_tanf(spm_unit, period)
