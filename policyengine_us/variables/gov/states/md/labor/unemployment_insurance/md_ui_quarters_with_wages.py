from policyengine_us.model_api import *


class md_ui_quarters_with_wages(Variable):
    documentation = """
    Number of standard base-period quarters in which covered wages were paid.
    On a claim based on federal civilian or military service, include quarters
    with federal wages assigned to Maryland, which count as if its law covered
    them (5 U.S.C. §§ 8502(b) and 8521(b)).

    This is a direct input because PolicyEngine cannot derive the number of
    quarters with covered wages from annual data.
    """

    value_type = int
    entity = Person
    label = "Maryland UI quarters with wages"
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.MD
    reference = (
        "https://mgaleg.maryland.gov/2026RS/Statute_Web/gle/8-802.pdf#page=1",
        "https://www.law.cornell.edu/uscode/text/5/8502",
        "https://www.law.cornell.edu/uscode/text/5/8521",
    )
