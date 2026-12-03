from policyengine_us.model_api import *


class hi_tanf_work_eligible_person(Variable):
    value_type = bool
    entity = Person
    label = "Hawaii TANF work-eligible individual"
    definition_period = MONTH
    reference = (
        "https://humanservices.hawaii.gov/wp-content/uploads/2018/09/656.1.pdf#page=7",
    )
    defined_for = StateCode.HI
    documentation = "Supply the agency's work eligibility determination when the available demographics do not establish it."

    def formula(person, period, parameters):
        year = period.this_year
        age = person("age", year)
        adult = ((age >= 18) & ~person("hi_tanf_child_eligible", period)) | person(
            "hi_tanf_independent_minor_parent", period
        )
        # Disability and reported SSI proxy the work-status exemptions.
        return (
            adult
            & (age < 65)
            & ~person("is_disabled", year)
            & ~person("receives_ssi", period)
        )
