from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ia.hhs.cca._application_family import (
    adults_application,
)


class ia_cca_outside_family(Variable):
    value_type = bool
    entity = Person
    label = "Lives with an Iowa CCA family but isn't in it"
    documentation = """
    The family is the parents of the children in care, their spouses and their
    children. If parent ids name a parent here for every minor, they show who is
    outside: an adult in a tax unit of their own whom no id or marriage ties to
    the family and who reports no other child, a parent of the children's
    parent, or a child of one of these. If the entries leave anyone's place
    open, no one is outside. A parent whom neither the ids nor
    own_children_in_household enter looks like another adult here.
    """
    definition_period = MONTH
    defined_for = StateCode.IA
    reference = [
        "https://www.legis.iowa.gov/docs/iac/chapter/441.170.pdf#page=4",
        "https://hhs.iowa.gov/media/3816/download#page=61",
    ]

    def formula(person, period, parameters):
        _, outside, _ = adults_application(person, period, parameters)
        return outside
