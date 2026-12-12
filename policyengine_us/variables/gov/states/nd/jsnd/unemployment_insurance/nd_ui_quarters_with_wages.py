from policyengine_us.model_api import *


class nd_ui_quarters_with_wages(Variable):
    """Number of base-period calendar quarters in which the claimant was paid wages. PolicyEngine cannot derive this weekly or quarterly
    figure from annual data, so it is a direct input that defaults to zero.
    """

    value_type = int
    entity = Person
    label = "North Dakota UI quarters with wages"
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.ND
    reference = ("https://ndlegis.gov/cencode/t52c06.pdf#page=8",)
