from policyengine_us.model_api import *


class va_tanf_qualifying_military_service(Variable):
    value_type = bool
    entity = Person
    label = "Meets the military service requirement for Virginia TANF alienage"
    definition_period = MONTH
    # No defined_for: a service member who lives in another state counts for
    # a child in Virginia (8 USC 1613(b)(2)(C) sets no residence test).
    documentation = (
        "Active duty other than for training or qualifying service and "
        "honorable discharge. The model uses is_military for active duty. "
        "The model uses is_veteran as a proxy for an honorable discharge "
        "with sufficient service. Enter false for this variable if those "
        "conditions are not met. The service member can live in any state. "
        "Supply known service details for every person in the simulation "
        "when overriding this formula for a month."
    )
    reference = (
        "https://www.dss.virginia.gov/media/vdss/benefit-programs/documents/tanfview/tanf/Chapter-200---Categorical-Eligibility-Requirements.pdf#page=30",
        "https://uscode.house.gov/us/usc/t8/s1613/#b-2",
    )

    def formula(person, period, parameters):
        year = period.this_year
        return person("is_military", year) | person("is_veteran", year)
