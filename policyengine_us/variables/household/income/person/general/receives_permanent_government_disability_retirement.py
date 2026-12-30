from policyengine_us.model_api import *


class receives_permanent_government_disability_retirement(Variable):
    value_type = bool
    entity = Person
    label = "Receives government disability retirement for a permanent disability"
    documentation = (
        "Whether the person receives disability retirement benefits from a "
        "federal, state, local or military plan because of a disability "
        "considered permanent under section 221(i) of the Social Security Act. "
        "With no answer, the model says yes for anyone with a benefit from such "
        "a plan and is_permanently_and_totally_disabled. That flag asks for "
        "total disability too and isn't Social Security's test. If you know the "
        "answer, enter it here: no for temporary pay from a state plan, for "
        "example, or yes for disability retired pay entered in "
        "military_retirement_pay."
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
