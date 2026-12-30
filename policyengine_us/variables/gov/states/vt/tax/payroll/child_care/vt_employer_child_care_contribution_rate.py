from policyengine_us.model_api import *


class vt_employer_child_care_contribution_rate(Variable):
    value_type = float
    entity = Person
    label = "Vermont employer child care contribution rate"
    documentation = (
        "Annual effective rate of the employer's share of the Vermont Child "
        "Care Contribution. Collection began July 1, 2024. The annual rate "
        "averages all twelve monthly rates, including zero for inactive "
        "months, assuming wages accrue evenly over the year."
    )
    definition_period = YEAR
    unit = "/1"
    defined_for = StateCode.VT
    reference = (
        "https://legislature.vermont.gov/statutes/fullchapter/32/246",
        "https://tax.vermont.gov/business/child-care-contribution",
    )

    def formula(person, period, parameters):
        months = period.get_subperiods(MONTH)
        return sum(
            parameters(month).gov.states.vt.tax.payroll.child_care.employer_rate
            for month in months
        ) / len(months)
