from policyengine_us.model_api import *


class ga_ui_second_high_quarter_wages(Variable):
    documentation = """
    Second-highest insured wages paid in a quarter of the regular base period
    of the claim being modeled. ga_ui_base_period_wages says which quarters and
    which wages to use, assigned federal service included.

    For a claim that continues past January 1, enter the same amount again for
    the new year. Left out, it grows with incomes.

    This is a direct input PolicyEngine cannot derive from annual data.
    """

    value_type = float
    entity = Person
    label = "Georgia UI second-highest-quarter insured wages"
    unit = USD
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.GA
    reference = "https://www.legis.ga.gov/api/document/docs/default-source/joint-features-document-library/t34-%28v26%29-pdf.pdf#page=67"
