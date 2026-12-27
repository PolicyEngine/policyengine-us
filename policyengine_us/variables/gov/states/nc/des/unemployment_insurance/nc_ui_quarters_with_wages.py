from policyengine_us.model_api import *


class nc_ui_quarters_with_wages(Variable):
    documentation = """
    Number of standard base-period quarters with covered wages paid.
    nc_ui_base_period_wages says which quarters and which wages to use,
    assigned federal service included. Take nothing out for an earlier North
    Carolina claim or benefit year. For a later benefit year, also enter
    nc_ui_quarters_with_wages_since_prior_benefit_year, which counts a
    different set of quarters.

    This is a direct input PolicyEngine cannot derive from annual data.
    """

    value_type = int
    entity = Person
    label = "North Carolina UI base-period quarters with wages"
    definition_period = YEAR
    default_value = 0
    reference = "https://www.ncleg.gov/EnactedLegislation/Statutes/HTML/BySection/Chapter_96/GS_96-14.1.html"
    defined_for = StateCode.NC
