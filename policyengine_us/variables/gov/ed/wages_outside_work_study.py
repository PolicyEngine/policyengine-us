from policyengine_us.model_api import *


class wages_outside_work_study(Variable):
    value_type = float
    entity = Person
    definition_period = YEAR
    unit = USD
    label = "Work-study participant's wages from other jobs"
    documentation = (
        "The part of a Federal Work-Study participant's employment_income that isn't "
        "work-study pay. Zero unless entered, so all of a participant's wages are "
        "taken to be work-study pay. Leave out pay from a state's or a school's own "
        "work-study program as far as the state's SNAP rules exclude it. It has no "
        "effect on a person who isn't a participant "
        "(is_federal_work_study_participant). SNAP counts a twelfth of it in each "
        "month. If the pay falls in some months only, enter "
        "monthly_wages_outside_work_study too."
    )
    reference = "https://www.ecfr.gov/current/title-7/section-273.9#p-273.9(b)(1)(vi)"
