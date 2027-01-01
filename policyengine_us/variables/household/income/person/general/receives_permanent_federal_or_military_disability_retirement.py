from policyengine_us.model_api import *


class receives_permanent_federal_or_military_disability_retirement(Variable):
    value_type = bool
    entity = Person
    label = (
        "Receives federal or military disability retirement for a permanent disability"
    )
    documentation = (
        "Whether the person receives disability retirement benefits from a "
        "federal civilian or military plan because of a disability considered "
        "permanent under section 221(i) of the Social Security Act. State and "
        "local plans have their own question, "
        "receives_permanent_state_or_local_disability_retirement. With no "
        "answer, the model says yes for anyone with an amount in "
        "disability_benefits_from_federal_plan or "
        "disability_benefits_from_military_plan and "
        "is_permanently_and_totally_disabled. That flag asks for total "
        "disability too and isn't Social Security's test. If you know the "
        "answer, enter it here. The model doesn't look at pension inputs, so "
        "enter yes for a permanent disability whose retired pay is only in "
        "military_retirement_pay. Whoever enters this variable for one person has to enter it for every "
        "person in the run: once one person has an entry, everybody without one "
        "reads as false instead of getting the calculated value "
        "(policyengine-core issue 810)."
    )
    definition_period = YEAR
    reference = (
        "https://uscode.house.gov/us/usc/t7/s2012/#j-3",
        "https://www.ecfr.gov/current/title-7/section-271.2",
        "https://uscode.house.gov/us/usc/t42/s421/#i",
    )

    def formula(person, period, parameters):
        federal = person("disability_benefits_from_federal_plan", period)
        military = person("disability_benefits_from_military_plan", period)
        permanent = person("is_permanently_and_totally_disabled", period)
        return ((federal > 0) | (military > 0)) & permanent
