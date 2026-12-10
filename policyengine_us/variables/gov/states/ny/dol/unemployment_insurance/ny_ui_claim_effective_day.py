from policyengine_us.model_api import *


class ny_ui_claim_effective_day(Variable):
    """Day of the modeled calendar year on which the original claim begins.

    January 1 is day 1; zero uses January 1 for undated annual situations.
    This selects the monetary eligibility limits under Labor Law § 527.
    """

    value_type = int
    entity = Person
    label = "New York UI claim effective day of the year"
    unit = "day"
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.NY
    reference = "https://www.nysenate.gov/legislation/laws/LAB/527"


def ny_ui_parameter_at_day(period, parameters, day, group, name):
    """Return a dated UI parameter for each person's day of the year."""
    last_offset = (period.stop.date - period.start.date).days
    offsets = clip(day - 1, 0, last_offset)
    distinct_offsets, inverse = np.unique(offsets, return_inverse=True)
    values = []
    for offset in distinct_offsets:
        instant = period.start.offset(int(offset), "day")
        ui = parameters(instant).gov.states.ny.dol.unemployment_insurance
        values.append(getattr(getattr(ui, group), name))
    return np.asarray(values)[inverse]
