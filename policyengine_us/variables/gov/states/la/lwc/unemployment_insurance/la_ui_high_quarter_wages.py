from policyengine_us.model_api import *


class la_ui_high_quarter_wages(Variable):
    documentation = """
    Gross wages for insured work paid in the base-period quarter with the
    highest such wages. la_ui_base_period_wages says which wages to enter and
    which to leave out, including federal service, wages transferred from other
    states and cancelled wages. For a claim that continues past January 1,
    leave the new year out and enter the day the benefit year began as a
    negative number (la_ui says why). This is a direct input that
    PolicyEngine cannot derive from annual data.
    """

    value_type = float
    entity = Person
    label = "Louisiana UI high quarter wages"
    unit = USD
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.LA
    reference = (
        "https://www.legis.la.gov/Legis/LawPrint.aspx?d=83555",
        "https://www.legis.la.gov/Legis/LawPrint.aspx?d=83611",
        "https://www.legis.la.gov/Legis/LawPrint.aspx?d=83614",
        "https://www.legis.la.gov/Legis/LawPrint.aspx?d=83615",
        "https://www.law.cornell.edu/uscode/text/5/8502",
        "https://www.law.cornell.edu/uscode/text/5/8521",
        "https://www.law.cornell.edu/cfr/text/20/616.8",
    )
