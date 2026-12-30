from policyengine_us.model_api import *


class medicaid_parent_work_hours(Variable):
    value_type = float
    entity = Person
    definition_period = MONTH
    default_value = -1
    label = "Reported monthly hours for Medicaid parental support"
    unit = "hour"
    documentation = (
        "Report each parent's actual or expected hours, including paid leave, "
        "for the North Dakota or Utah parent and caretaker relative group. "
        "Use the state's countable hours for self-employment. A value of "
        "zero means no paid hours. The default of -1 uses this parent's "
        "usual weekly hours, which default to zero."
    )
    reference = (
        "https://www.nd.gov/dhs/policymanuals/51003/Content/510-03-35-10.htm",
        "https://oepmanuals.dhhs.utah.gov/300_Medicaid_Programs/345-2_Deprivation_of_Support.htm",
    )

    def formula(person, period, parameters):
        # Hours describe one benefit month. An earlier report must not
        # displace this parent's usual-hours fallback in an unreported month.
        return -1
