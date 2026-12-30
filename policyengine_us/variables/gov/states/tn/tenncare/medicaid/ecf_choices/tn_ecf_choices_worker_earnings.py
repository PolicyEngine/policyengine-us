from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi.eligibility.income._ssi_student_exclusion import (
    ssi_earned_in_month,
)


class tn_ecf_choices_worker_earnings(Variable):
    value_type = float
    entity = Person
    label = "Monthly earnings of the Tennessee ECF CHOICES worker"
    definition_period = MONTH
    defined_for = StateCode.TN
    unit = USD
    documentation = (
        "Provide current paid work and net self-employment income before "
        "disregards when monthly earnings differ from the annual average."
    )
    reference = (
        "https://www.law.cornell.edu/regulations/tennessee/Tenn-Comp-R-Regs-1200-13-20-.02",
        "https://www.law.cornell.edu/regulations/tennessee/Tenn-Comp-R-Regs-1200-13-20-.08",
    )

    def formula_2026(person, period, parameters):
        return max_(
            0,
            ssi_earned_in_month(person, period)
            + person("farm_operations_income", period)
            + person("partnership_self_employment_net_earnings", period),
        )
