from policyengine_us.model_api import *


class ga_ui_claim_filing_month(Variable):
    documentation = """
    Calendar month (1–12) the initial claim was filed. For a later claim, use
    the month that claim was filed, not the earlier one's. The default of zero
    uses the rate in force during the first half-year. A later year without its
    own value keeps the last number entered.

    This is a direct input PolicyEngine cannot derive from annual data.
    """

    value_type = int
    entity = Person
    label = "Georgia UI month the initial claim was filed"
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.GA
    reference = "https://www.legis.ga.gov/api/document/docs/default-source/joint-features-document-library/t34-%28v26%29-pdf.pdf#page=70"
