from policyengine_us.model_api import *


class ga_ui_gross_weekly_earnings(Variable):
    documentation = """
    Gross earnings applicable to a claimed week, excluding jury duty pay. The
    model assumes the same amount in every claimed week.

    For a claim that continues past January 1, enter the new year's amount even
    if it has not changed. Left out, it grows with incomes.

    This is a direct input PolicyEngine cannot derive from annual data.
    """

    value_type = float
    entity = Person
    label = "Georgia UI gross earnings per claimed week"
    unit = USD
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.GA
    reference = "https://www.legis.ga.gov/api/document/docs/default-source/joint-features-document-library/t34-%28v26%29-pdf.pdf#page=70"
