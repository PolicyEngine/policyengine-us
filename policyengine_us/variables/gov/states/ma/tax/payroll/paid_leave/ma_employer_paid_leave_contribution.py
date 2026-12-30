from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ma.tax.payroll.paid_leave.ma_paid_leave_taxable_wages import (
    ma_paid_leave_amounts,
)


class ma_employer_paid_leave_contribution(Variable):
    value_type = float
    entity = Person
    label = "Massachusetts employer paid leave contribution"
    documentation = (
        "Employer-side Massachusetts Paid Family and Medical Leave "
        "contribution: the part of each contribution the employer may not "
        "deduct, for employers with 25 or more covered individuals (use "
        "headcount only when the covered count is -1), plus the permitted employee "
        "share the employer does not deduct, which it must still remit "
        "(458 CMR 2.05(5))."
    )
    definition_period = YEAR
    unit = USD
    defined_for = StateCode.MA
    reference = (
        "https://malegislature.gov/Laws/GeneralLaws/PartI/TitleXXII/Chapter175M/Section6",
        "https://malegislature.gov/Laws/SessionLaws/Acts/2026/Chapter101",
        "https://www.mass.gov/doc/458-cmr-2-family-and-medical-leave/download#page=12",
    )

    def formula(person, period, parameters):
        permitted, mandatory = ma_paid_leave_amounts(person, period, parameters)
        deducted = person("state_payroll_premium_deduction_share", period).astype(
            np.float64
        )
        return mandatory + (1 - deducted) * permitted
