from policyengine_us.model_api import *


class la_ui_gross_weekly_earnings(Variable):
    documentation = """
    Before-tax earnings in a typical claimed week, tips, commissions and
    bonuses included. The model applies this one weekly amount to every week of
    the year. For a claim that continues past January 1, enter it again even if
    it has not changed, because it grows with incomes when carried over. This
    is a direct input that PolicyEngine cannot derive from annual data.
    """

    value_type = float
    entity = Person
    label = "Louisiana UI gross weekly earnings"
    unit = USD
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.LA
    reference = (
        "https://www.legis.la.gov/Legis/LawPrint.aspx?d=83606",
        "https://www.laworks.net/Downloads/UI/UIBenefitRightsInformation.pdf#page=2",
    )
