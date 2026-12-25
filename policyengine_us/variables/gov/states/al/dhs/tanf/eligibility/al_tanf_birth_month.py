from policyengine_us.model_api import *


class al_tanf_birth_month(Variable):
    value_type = int
    entity = Person
    definition_period = YEAR
    label = "Birth month for Alabama TANF"
    documentation = (
        "Enter 1 through 12 if known. When supplied, age is the age the "
        "person reaches in the calendar year. Zero uses annual age for all months."
    )
    reference = "https://admincode.legislature.state.al.us/api/chapter/660-2-2#page=13"
