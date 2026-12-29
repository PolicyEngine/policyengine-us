from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.vt.tax.payroll.child_care.vt_child_care_contribution_wages import (
    vt_child_care_covered_year_fraction,
)


class vt_employee_child_care_contribution(Variable):
    value_type = float
    entity = Person
    label = "Vermont employee child care contribution"
    documentation = (
        "Employee-side Vermont Child Care Contribution. The employer pays the "
        "contribution and may withhold up to a quarter of it from wages "
        "(32 V.S.A. s. 10553(a)(1)); this is that permitted share times "
        "state_payroll_premium_deduction_share."
    )
    definition_period = YEAR
    unit = USD
    defined_for = StateCode.VT
    reference = "https://legislature.vermont.gov/statutes/section/32/246/10553"

    def formula(person, period, parameters):
        rate = person("vt_employee_child_care_contribution_rate", period)
        wages = person("vt_child_care_covered_wages", period)
        permitted = (
            rate / vt_child_care_covered_year_fraction(period, parameters) * wages
        )
        return permitted * person("state_payroll_premium_deduction_share", period)
