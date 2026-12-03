from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ne.dhhs.aabd._essential_person_budget import (
    uses_essential_person_budget,
)


class ne_aabd(Variable):
    value_type = float
    entity = Person
    label = "Nebraska Aid to the Aged, Blind, or Disabled"
    unit = USD
    definition_period = MONTH
    defined_for = "ne_aabd_eligible"
    reference = (
        "https://dhhs.ne.gov/Documents/Title-469-Complete.pdf#page=126",
        "https://dhhs.ne.gov/Documents/469-000-211.pdf",
        "https://www.ssa.gov/policy/docs/progdesc/ssi_st_asst/2011/ne.pdf#page=1",
    )

    def formula(person, period):
        # The SSI budget subtracts available non-spouse essential-person
        # income and the federal SSI benefit rate from gross requirements.
        standard_of_need = person("ne_aabd_standard_of_need", period)
        essential_person_income = where(
            uses_essential_person_budget(person, period),
            max_(0, person("ne_aabd_essential_person_income", period)),
            0,
        )
        federal_ssi = person("ssi_amount_if_eligible", period)
        return max_(0, standard_of_need - essential_person_income - federal_ssi)
