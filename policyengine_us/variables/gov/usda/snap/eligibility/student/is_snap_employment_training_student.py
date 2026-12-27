from policyengine_us.model_api import *


class is_snap_employment_training_student(Variable):
    value_type = bool
    entity = Person
    label = "SNAP student placed in higher education through an employment and training program"
    documentation = (
        "Whether this person was placed in an institution of higher education "
        "through a qualifying employment and training program (WIOA, a SNAP "
        "E&T program, the Trade Act, or a state or local program). Mere "
        "enrollment in college or in unrelated job training does not qualify: "
        "the placement must come through the program."
    )
    definition_period = YEAR
    reference = (
        "https://www.ecfr.gov/current/title-7/section-273.5#p-273.5(b)(11)",
        "https://uscode.house.gov/us/usc/t7/s2015/#e-3",
    )
