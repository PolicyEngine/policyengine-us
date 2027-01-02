from policyengine_us.model_api import *


class ak_ui_high_quarter_wages(Variable):
    documentation = """
    Highest quarterly wages from the Alaska monetary determination.

    For an extension, use the highest amount after adding each extension
    quarter's wages to the corresponding quarter of incapacity under
    8 AAC 85.075(b)(5).

    Pick the quarter, and total its wages, from the same wages that
    ak_ui_base_period_wages asks for:
    - Put wages in the quarter they were paid in (AS 23.20.350(a)), but a back
      pay award in the quarters it was earned for (AS 23.20.530(a)).
    - Federal civilian or military service: on a claim based on it, include
      pay for the service assigned to Alaska, as if Alaska covered it (5 U.S.C.
      §§ 8502(b) and 8521; ak_ui says which military amount to enter).
    - Other states' wages: on a combined-wage claim that Alaska pays, include
      those transferred to Alaska (20 C.F.R. § 616.8(a)).
    - Wages in a quarter that an earlier claim also used: include them. We
      found no Alaska text that bars it, apart from the AS 23.20.376(b) limit
      that ak_ui describes, so this is the model's choice.
    - For a claim that continues past January 1, leave the new year out, and
      enter the day the benefit year began as a negative number. The amount
      then stays as it is. Without that day it grows with incomes, which can
      change the benefit. For a 53-week claim that runs past two New Years,
      enter it for the second year too.

    PolicyEngine cannot derive this input from annual data.
    """

    value_type = float
    entity = Person
    label = "Alaska UI high-quarter wages"
    unit = USD
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.AK
    reference = (
        "https://www.akleg.gov/basis/statutes.asp#23.20.350",
        "https://www.akleg.gov/basis/statutes.asp#23.20.376",
        "https://www.akleg.gov/basis/statutes.asp#23.20.530",
        "https://www.law.cornell.edu/regulations/alaska/8-AAC-85.075",
        "https://www.law.cornell.edu/uscode/text/5/8502",
        "https://www.law.cornell.edu/uscode/text/5/8521",
        "https://www.law.cornell.edu/cfr/text/20/616.8",
    )
