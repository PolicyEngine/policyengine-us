from policyengine_us.model_api import *


class VTCCFAPCareSchedule(Enum):
    PART_TIME = "Part Time"
    FULL_TIME = "Full Time"
    EXTENDED_CARE = "Extended Care"


class vt_ccfap_care_schedule(Variable):
    value_type = Enum
    entity = Person
    possible_values = VTCCFAPCareSchedule
    default_value = VTCCFAPCareSchedule.FULL_TIME
    definition_period = MONTH
    defined_for = StateCode.VT
    label = "Vermont CCFAP care schedule"
    reference = "https://outside.vermont.gov/dept/DCF/Shared%20Documents/CDD/CCFAP/CCFAP-State-Rates.pdf"

    def formula(person, period, parameters):
        p = parameters(period).gov.states.vt.dcf.ccfap.care_schedule
        year = period.this_year
        hours = person("childcare_hours_per_week", year)
        days = person("childcare_days_per_week", year)
        daily_hours = person("childcare_hours_per_day", year)
        # A sibling's weekly input can leave this child's weekly hours at zero.
        use_daily = (hours <= 0) & (days > 0) & (daily_hours > 0)
        hours = where(use_daily, days * daily_hours, hours)
        # Section I B 3: part time is up to 25 hours, and extended care is over 50.
        # In 32 bits a product of days and hours can land just above a limit.
        return p.hours.calc(np.round(hours, 5), right=True)
