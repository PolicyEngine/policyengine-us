from policyengine_us.model_api import *


class id_ui_high_quarter_wages(Variable):
    documentation = """
    Wages in covered employment (Idaho Code § 72-1367(1)) in the highest
    quarter of the regular base period, "the first four (4) of the last five
    (5) completed calendar quarters immediately preceding the beginning of a
    benefit year" (§ 72-1306).

    Pick the quarter, and total its wages, from the same wages that
    id_ui_base_period_wages asks for:
    - Federal civilian or military service: on a claim based on it, include
      pay for the service assigned to Idaho, as if Idaho covered it (5 U.S.C.
      §§ 8502(b) and 8521; id_ui says which military amount to enter).
    - Other states' wages: on a combined-wage claim that Idaho pays, include
      those transferred to Idaho (20 C.F.R. § 616.8(a)).
    - Wages in a quarter that an earlier claim also used: include them. We
      found no Idaho text that bars it, but the law does not settle it, so
      this is the model's choice.
    - For a claim that continues past January 1, leave the new year out, and
      enter the day the benefit year began as a negative number. The amount
      then stays as it is. Without that day it grows with incomes, which can
      raise the weekly benefit amount.

    This is a direct input because PolicyEngine cannot derive it from annual
    household data. It defaults to zero and must be supplied by the user.
    """

    value_type = float
    entity = Person
    label = "Idaho UI high-quarter wages"
    unit = USD
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.ID
    reference = (
        "https://legislature.idaho.gov/statutesrules/idstat/Title72/T72CH13/SECT72-1367/",
        "https://legislature.idaho.gov/statutesrules/idstat/Title72/T72CH13/SECT72-1306/",
        "https://www.law.cornell.edu/uscode/text/5/8502",
        "https://www.law.cornell.edu/uscode/text/5/8521",
        "https://www.law.cornell.edu/cfr/text/20/616.8",
    )
