from policyengine_us.model_api import *


class ak_ui_quarters_with_wages(Variable):
    documentation = """
    Count of paid quarters from the Alaska monetary determination.

    Use the same quarters as the high-quarter input. Count a quarter with
    combined wages under 8 AAC 85.075(b)(5) once.

    Count the quarters that hold any of the wages that ak_ui_base_period_wages
    asks for:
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
    - A claim that continues past January 1: a later year without its own
      value keeps the last count entered, unless another person in the
      simulation has a value for that year: then a blank counts as zero, so
      enter the count again for everyone.

    PolicyEngine cannot derive this input from annual data.
    """

    value_type = int
    entity = Person
    label = "Alaska UI base-period quarters with wages"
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
