from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ia.hhs.cca._application_family import (
    adults_application,
)


class ia_cca_is_one_family(Variable):
    value_type = bool
    entity = SPMUnit
    label = "The entries show one family on the adults' Iowa CCA application"
    documentation = """
    This is false if the children in care may belong to two families, or if the
    entries leave open who is in the family. Then the income limits and the
    in-home rate don't follow each child's own family.
    """
    definition_period = MONTH
    defined_for = StateCode.IA
    reference = [
        "https://www.legis.iowa.gov/docs/iac/chapter/441.170.pdf#page=4",
        "https://hhs.iowa.gov/media/3816/download#page=60",
    ]

    def formula(spm_unit, period, parameters):
        _, _, is_settled = adults_application(spm_unit.members, period, parameters)
        return spm_unit.any(is_settled)
