from policyengine_us.model_api import *


class md_ui_high_quarter_wages(Variable):
    documentation = """
    Covered wages paid in the highest-paid quarter of the standard base period.
    On a claim based on federal civilian or military service, federal wages
    assigned to Maryland count as if its law covered them (5 U.S.C. §§ 8502(b)
    and 8521(b)): use them in picking the quarter, and include the ones paid
    in it. md_ui says which military amount to enter.

    This is a direct input because PolicyEngine cannot derive wages paid in
    a specific calendar quarter from annual data.
    """

    value_type = float
    entity = Person
    label = "Maryland UI high quarter wages"
    unit = USD
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.MD
    reference = (
        "https://mgaleg.maryland.gov/2026RS/Statute_Web/gle/8-802.pdf#page=1",
        "https://www.law.cornell.edu/uscode/text/5/8502",
        "https://www.law.cornell.edu/uscode/text/5/8521",
    )
