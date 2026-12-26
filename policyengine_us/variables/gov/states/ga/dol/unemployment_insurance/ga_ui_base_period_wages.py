from policyengine_us.model_api import *


class ga_ui_base_period_wages(Variable):
    documentation = """
    Total insured wages paid in the regular base period of the claim being
    modeled, the two highest quarters included. The regular base period is the
    first four of the last five completed calendar quarters before the benefit
    year (O.C.G.A. § 34-8-21(a)). For a later claim, use the new claim's base
    period, not the earlier one's.
    - Insured wages are pay for work that Georgia's unemployment insurance law
      covers. ga_ui lists what the law leaves out. Put pay in the quarter in
      which it was paid (Rule 300-2-2-.02(8)), and do not stop at the taxable
      wage limit.
    - Federal civilian or military service: the law leaves it out of
      "employment" (§ 34-8-35(n)(4)), but on a claim based on it, include the
      service assigned to Georgia. ga_ui says which military amount to enter.
    - A claim that continues past January 1: enter the same amount again for
      the new year. Left out, it grows with incomes, which can change the
      weekly benefit amount and the test for a later benefit year.

    This is a direct input PolicyEngine cannot derive from annual data.
    """

    value_type = float
    entity = Person
    label = "Georgia UI total insured base-period wages"
    unit = USD
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.GA
    # PDF page 67, and § 34-8-35(j) and (n) on pages 35-45
    reference = (
        "https://www.legis.ga.gov/api/document/docs/default-source/joint-features-document-library/t34-%28v26%29-pdf.pdf#page=67",
        "https://www.legis.ga.gov/api/document/docs/default-source/joint-features-document-library/t34-%28v26%29-pdf.pdf#page=35",
        "https://codes.findlaw.com/ga/title-34-labor-and-industrial-relations/ga-code-sect-34-8-21/",
        "https://codes.findlaw.com/ga/title-34-labor-and-industrial-relations/ga-code-sect-34-8-49/",
        "https://rules.sos.ga.gov/GAC/300-2-2",
        "https://www.law.cornell.edu/uscode/text/5/8502",
        "https://www.law.cornell.edu/uscode/text/5/8521",
    )
