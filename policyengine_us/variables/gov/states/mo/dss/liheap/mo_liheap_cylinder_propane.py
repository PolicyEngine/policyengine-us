from policyengine_us.model_api import *


class mo_liheap_cylinder_propane(Variable):
    value_type = bool
    entity = SPMUnit
    definition_period = YEAR
    label = "Heats with cylinder propane for Missouri LIHEAP"
    defined_for = StateCode.MO
    documentation = "Whether a household whose heating_type is PROPANE buys its propane in cylinders rather than tank deliveries. This is the model's reading: Missouri's sources name the category without defining it. Missouri's application lists tank propane and cylinder propane as separate fuel sources with separate Energy Assistance amounts. Ignored for other heating types."
    reference = (
        "https://dssmanuals.mo.gov/wp-content/uploads/2022/02/liheap-application.pdf#page=1",
        "https://liheapch.acf.gov/docs/2027/state-plans/MO_Plan_2027.pdf#page=22",
    )
