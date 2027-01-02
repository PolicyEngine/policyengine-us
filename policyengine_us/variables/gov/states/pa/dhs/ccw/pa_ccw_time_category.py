from policyengine_us.model_api import *
from policyengine_us.tools.childcare import childcare_hours_for_daily_schedule


class PACCWTimeCategory(Enum):
    FULL_TIME = "Full Time"
    PART_TIME = "Part Time"


class pa_ccw_time_category(Variable):
    value_type = Enum
    entity = Person
    possible_values = PACCWTimeCategory
    default_value = PACCWTimeCategory.FULL_TIME
    definition_period = MONTH
    label = "Pennsylvania CCW time category"
    defined_for = StateCode.PA
    reference = "https://www.pa.gov/content/dam/copapwp-pagov/en/dhs/documents/docs/documents/ocdel/c_263528.pdf#page=5"

    def formula(person, period, parameters):
        p = parameters(period).gov.states.pa.dhs.ccw
        # Unresolved hours retain full-time pricing; attendance and expense
        # rules still determine payment.
        hours_per_day = childcare_hours_for_daily_schedule(person, period)
        return where(
            (hours_per_day == 0) | (hours_per_day >= p.full_time_hours_per_day),
            PACCWTimeCategory.FULL_TIME,
            PACCWTimeCategory.PART_TIME,
        )
