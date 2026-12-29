from policyengine_us.model_api import *


class wages_outside_work_study(Variable):
    value_type = float
    entity = Person
    definition_period = YEAR
    unit = USD
    label = "Work-study participant's wages from other jobs"
    documentation = (
        "The part of a Federal Work-Study participant's employment_income that isn't "
        "work-study pay. Enter the current year's total from other jobs, including "
        "$0 if a job ended last year and there is no other pay this year. If left "
        "blank, an earlier year's total can carry forward with an adjustment. "
        "Last year's monthly entries alone do not show that a job continues. "
        "Leave out pay from a state's or a school's own "
        "work-study program as far as the state's SNAP rules exclude it. It has no "
        "effect on a person who isn't a participant "
        "(is_federal_work_study_participant). SNAP generally counts a twelfth of "
        "the total each month. If pay varies and the state does not average it, "
        "also enter monthly_wages_outside_work_study for all twelve months."
    )
    reference = "https://www.ecfr.gov/current/title-7/section-273.9#p-273.9(b)(1)(vi)"
