from policyengine_us.model_api import *


class is_snap_work_incentive_student(Variable):
    value_type = bool
    entity = Person
    label = "SNAP student enrolled in higher education through a work incentive program"
    documentation = (
        "Whether this person was enrolled in an institution of higher "
        "education as a result of participation in a work incentive program "
        "under title IV of the Social Security Act (the Job Opportunities and "
        "Basic Skills program or its TANF successor). Mere participation in a "
        "work program does not qualify: the enrollment must result from the "
        "program."
    )
    definition_period = YEAR
    reference = (
        "https://www.ecfr.gov/current/title-7/section-273.5#p-273.5(b)(4)",
        "https://uscode.house.gov/us/usc/t7/s2015/#e-7",
    )
