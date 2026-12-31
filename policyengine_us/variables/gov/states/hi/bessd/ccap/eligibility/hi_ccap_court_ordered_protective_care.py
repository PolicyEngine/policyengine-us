from policyengine_us.model_api import *


class hi_ccap_court_ordered_protective_care(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    defined_for = StateCode.HI
    label = "Hawaii CCAP child in court-ordered protective care"
    reference = (
        "https://humanservices.hawaii.gov/bessd/files/2021/09/CHAPTER-17-798.3-Child-Care-Payments.pdf#page=19",
        "https://humanservices.hawaii.gov/bessd/files/2013/01/HAR-17-798.2-Child-Care-Services-Rules.pdf#page=14",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.hi.bessd.ccap.age
        child = person("age", period.this_year) < p.protective_child_limit
        services = person("receives_or_needs_protective_services", period.this_year)
        plan = person.spm_unit("hi_ccap_has_court_ordered_child_care_plan", period)
        return child & services & plan
