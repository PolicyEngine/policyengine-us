from policyengine_us.model_api import *


class receives_permanent_state_or_local_disability_retirement(Variable):
    value_type = bool
    entity = Person
    label = "Receives state or local disability retirement for a permanent disability"
    documentation = (
        "Whether the person receives disability retirement benefits from a "
        "state or local government plan because of a disability considered "
        "permanent under section 221(i) of the Social Security Act. Federal and "
        "military plans have their own question, "
        "receives_permanent_federal_or_military_disability_retirement. With no "
        "answer, the model says yes for anyone with an amount in "
        "disability_benefits_from_state_or_local_plan and "
        "is_permanently_and_totally_disabled. That flag asks for total "
        "disability too and isn't Social Security's test. If you know the "
        "answer, enter it here: no, for example, for temporary pay while still "
        "employed. The model doesn't look at pension inputs, so enter yes for a "
        "permanent disability pension that is only in "
        "taxable_public_pension_income. Whoever enters this variable for one "
        "person has to enter it for every person in the run: once one person "
        "has an entry, everybody without one reads as false instead of getting "
        "the calculated value (policyengine-core issue 810)."
    )
    definition_period = YEAR
    reference = (
        "https://uscode.house.gov/us/usc/t7/s2012/#j-3",
        "https://uscode.house.gov/us/usc/t42/s421/#i",
        "https://policies.ncdhhs.gov/wp-content/uploads/EP-300-5.1.2026.pdf#page=13",
    )

    def formula(person, period, parameters):
        benefits = person("disability_benefits_from_state_or_local_plan", period)
        permanent = person("is_permanently_and_totally_disabled", period)
        return (benefits > 0) & permanent
