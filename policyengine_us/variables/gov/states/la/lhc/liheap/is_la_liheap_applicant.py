from policyengine_us.model_api import *


class is_la_liheap_applicant(Variable):
    value_type = bool
    entity = Person
    definition_period = YEAR
    label = "Applicant for Louisiana LIHEAP"
    documentation = (
        "Identify one applicant per SPM unit. With no unique applicant, "
        "the household age tests apply. For an applicant under 60 in "
        "subsidized housing, also enter la_liheap_current_monthly_energy_cost. "
        "Without it, a yearly bill no larger than the yearly utility allowance "
        "means no award."
    )
    reference = "https://www.lhc.la.gov/hubfs/Document%20Libraries/Energy%20Assistance/Louisiana%20LIHEAP%20Service%20Delivery%20Guide%20-%20FINAL%20-%20Effective%20April%201%2c%202026.pdf#page=46"
