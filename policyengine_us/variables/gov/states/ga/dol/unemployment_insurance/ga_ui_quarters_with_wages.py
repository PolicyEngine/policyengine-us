from policyengine_us.model_api import *


class ga_ui_quarters_with_wages(Variable):
    documentation = """
    Number of regular base-period quarters with paid insured wages, for the
    claim being modeled. ga_ui_base_period_wages says which quarters and which
    wages to use, assigned federal service included. A later year without its
    own value keeps the last number entered.

    This is a direct input PolicyEngine cannot derive from annual data.
    """

    value_type = int
    entity = Person
    label = "Georgia UI base-period quarters with insured wages"
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.GA
    reference = "https://www.legis.ga.gov/api/document/docs/default-source/joint-features-document-library/t34-%28v26%29-pdf.pdf#page=67"
