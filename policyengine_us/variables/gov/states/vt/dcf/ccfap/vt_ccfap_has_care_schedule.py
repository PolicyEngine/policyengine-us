from policyengine_us.model_api import *
from policyengine_us.tools.general import has_input_for_period


def _has_schedule(person, year):
    # Once anyone types weekly hours, Core fills 0 for a child whose care the
    # household enters by days, so any positive schedule input counts, and a
    # negative one counts the same as zero. Weekly hours no one types are a
    # product of the daily inputs, positive when both are negative.
    schedule_inputs = [
        "childcare_hours_per_day",
        "childcare_days_per_week",
        "childcare_attending_days_per_month",
    ]
    weekly_hours = "childcare_hours_per_week"
    if has_input_for_period(person.simulation, weekly_hours, year):
        schedule_inputs.append(weekly_hours)
    return np.any([person(schedule, year) > 0 for schedule in schedule_inputs], axis=0)


class vt_ccfap_has_care_schedule(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    defined_for = StateCode.VT
    label = "Child with a care schedule for Vermont CCFAP"
    documentation = (
        "Whether the household enters positive care hours or days for a child "
        "under 18 or a child CCFAP covers. The model uses them to estimate "
        "attendance."
    )
    reference = (
        # PDF page 13 covers actual attendance.
        "https://outside.vermont.gov/dept/DCF/Shared%20Documents/CDD/CCFAP/CCFAP-Regulations.pdf#page=13",
        # PDF pages 6 and 11 cover coded days and payment for weeks of
        # submitted attendance.
        "https://outside.vermont.gov/dept/DCF/Shared%20Documents/CDD/Act76/Memo-Act-76-CCFAP-Rule-Revision.pdf#page=6",
        "https://outside.vermont.gov/dept/DCF/Shared%20Documents/CDD/Act76/Memo-Act-76-CCFAP-Rule-Revision.pdf#page=11",
    )

    def formula(person, period, parameters):
        year = period.this_year
        # A family's assets do not change who attended or shared a bill.
        covered_age = person("vt_ccfap_child_before_assets", period) | person(
            "vt_ccfap_eligible_child", period
        )
        minor = person("age_in_month", period) < 18
        return _has_schedule(person, year) & (minor | covered_age)
