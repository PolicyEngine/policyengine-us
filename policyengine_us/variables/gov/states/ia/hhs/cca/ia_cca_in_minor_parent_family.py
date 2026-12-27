from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ia.hhs.cca._minor_parent_application import (
    minor_parent_family,
)


class ia_cca_in_minor_parent_family(Variable):
    value_type = bool
    entity = Person
    label = "In the family of a minor parent who applies for Iowa CCA"
    documentation = """
    The family is the parents of the minor's child in care and those parents'
    children. The minor's own parents and siblings aren't in it, and neither is a
    partner's other child in care who has another parent here.
    """
    definition_period = MONTH
    defined_for = StateCode.IA
    reference = [
        "https://www.legis.iowa.gov/docs/iac/chapter/441.170.pdf#page=4",
        "https://hhs.iowa.gov/media/3816/download#page=60",
    ]

    def formula(person, period, parameters):
        _, in_family = minor_parent_family(person, period, parameters)
        return in_family
