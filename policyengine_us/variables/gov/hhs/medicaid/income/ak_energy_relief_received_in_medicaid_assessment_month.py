from policyengine_us.model_api import *


class ak_energy_relief_received_in_medicaid_assessment_month(Variable):
    value_type = bool
    entity = Person
    label = "Received Alaska energy relief in the Medicaid assessment month"
    definition_period = YEAR
    reference = "https://www.ecfr.gov/current/title-42/section-435.603#p-435.603(e)(1)"
    documentation = (
        "Use one assessment month for the situation. Set true only for each "
        "person paid in that month. An omitted year defaults to false. The "
        "year's Medicaid, premium tax credit, WIC and net income then follow "
        "that month. Take one twelfth of them and eleven twelfths of the "
        "result without the entry."
    )

    def formula(person, period, parameters):
        return False
