from policyengine_us.model_api import *


class receives_permanent_government_disability_retirement(Variable):
    value_type = bool
    entity = Person
    label = "Receives government disability retirement for a permanent disability"
    documentation = (
        "Whether the person receives disability retirement benefits from a "
        "federal, state, local or military plan because of a permanent "
        "disability. The law refers to a disability considered permanent under "
        "section 221(i) of the Social Security Act. "
        "is_permanently_and_totally_disabled stands in for that finding, so "
        "benefits alone don't count."
    )
    definition_period = YEAR
    reference = (
        "https://uscode.house.gov/us/usc/t7/s2012/#j-3",
        "https://www.ecfr.gov/current/title-7/section-271.2",
        "https://uscode.house.gov/us/usc/t42/s421/#i",
    )

    def formula(person, period, parameters):
        benefits = add(
            person,
            period,
            [
                "disability_benefits_from_federal_plan",
                "disability_benefits_from_state_or_local_plan",
                "disability_benefits_from_military_plan",
            ],
        )
        permanent = person("is_permanently_and_totally_disabled", period)
        return (benefits > 0) & permanent
