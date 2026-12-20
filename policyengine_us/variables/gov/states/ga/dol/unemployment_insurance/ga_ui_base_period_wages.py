from policyengine_us.model_api import *


class ga_ui_base_period_wages(Variable):
    """Total insured wages paid in the regular base period.

    This is a direct input PolicyEngine cannot derive from annual data.
    """

    value_type = float
    entity = Person
    label = "Georgia UI total insured base-period wages"
    unit = USD
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.GA
    reference = "https://www.legis.ga.gov/api/document/docs/default-source/joint-features-document-library/t34-%28v26%29-pdf.pdf#page=67"
