from policyengine_us.model_api import *


class ca_ui_high_quarter_wages(Variable):
    documentation = """
    Covered wages in the highest-paid quarter of the standard base period under
    Cal. Unemp. Ins. Code § 1281(a) and (d).
    - Count the same wages as in ca_ui_base_period_wages. Leave out wages that
      an earlier claim used (§ 1275(a)), and disability benefits and workers'
      compensation (§ 1277.5). Include earlier wages that no claim used. On a
      claim based on federal civilian or military service, include the service
      assigned to California; ca_ui_base_period_wages says which military
      amount to enter.
    - This is the new claim's base period. Enter pay from the 52 weeks after an
      earlier claim began in ca_ui_high_quarter_wages_in_prior_benefit_year,
      even if the same pay also counts here.
    - A claim that continues past January 1: enter the same amount again for
      the new year. Left out, it grows with incomes, which can raise the weekly
      benefit amount.

    This is a direct input, set through the household calculator: PolicyEngine
    cannot derive quarterly wages from annual data. It defaults to zero.
    """

    value_type = float
    entity = Person
    label = "California UI high quarter wages"
    unit = USD
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.CA
    reference = (
        "https://www.leginfo.ca.gov/pub/07-08/bill/asm/ab_0751-0800/ab_798_bill_20071005_chaptered.html",
        "https://leginfo.legislature.ca.gov/faces/codes_displaySection.xhtml?lawCode=UIC&sectionNum=1275.",
        "https://leginfo.legislature.ca.gov/faces/codes_displaySection.xhtml?lawCode=UIC&sectionNum=1277.5.",
        "https://www.law.cornell.edu/uscode/text/5/8502",
        "https://www.law.cornell.edu/uscode/text/5/8521",
    )
