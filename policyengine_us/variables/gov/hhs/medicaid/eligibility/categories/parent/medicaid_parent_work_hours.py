from policyengine_us.model_api import *


class medicaid_parent_work_hours(Variable):
    value_type = float
    entity = Person
    definition_period = MONTH
    label = "Monthly hours counted for Medicaid parental support"
    unit = "hour"
    documentation = (
        "Report each parent's actual or expected hours, including paid leave, "
        "for the North Dakota or Utah parent and caretaker relative group. "
        "Use the state's countable hours for self-employment. Usual weekly "
        "hours stand in for months without a report. Missing usual hours "
        "default to zero."
    )
    reference = (
        "https://www.nd.gov/dhs/policymanuals/51003/Content/510-03-35-10.htm",
        "https://oepmanuals.dhhs.utah.gov/300_Medicaid_Programs/345-2_Deprivation_of_Support.htm",
    )

    def formula(person, period, parameters):
        return (
            person("weekly_hours_worked", period.this_year)
            * WEEKS_IN_YEAR
            / MONTHS_IN_YEAR
        )
