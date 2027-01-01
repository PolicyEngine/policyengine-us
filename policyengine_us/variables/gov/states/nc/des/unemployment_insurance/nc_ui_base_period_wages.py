from policyengine_us.model_api import *


class nc_ui_base_period_wages(Variable):
    documentation = """
    Covered wages paid in the standard base period of the claim being modeled:
    the first four of the last five completed calendar quarters before the
    benefit year (G.S. 96-1(b)(3)). For a later claim, use the new claim's base
    period, not the earlier one's.
    - Covered wages are pay that North Carolina's unemployment insurance law
      counts. nc_ui lists what the law leaves out. Put pay in the quarter in
      which it was paid. Back pay awarded and paid after the base period for a
      discharge goes in the quarter in which it should have been paid (04 NCAC
      24A .0105(a)(11)); nc_ui gives the conditions. Do not stop at the taxable
      wage limit.
    - Take nothing out for an earlier North Carolina claim that used the same
      wages, or because an earlier benefit year began after they were paid.
    - On a combined-wage claim, include the wages that other states transfer. A
      state does not transfer wages it already used to set up a benefit year
      (20 C.F.R. § 616.9(b)(1)).
    - Federal civilian or military service: include the service assigned to
      North Carolina on a claim based on it. nc_ui says which military amount
      to enter.
    - A claim that continues past January 1: enter the same amount again for
      the new year. Left out, it grows with incomes.

    This is a direct input PolicyEngine cannot derive from annual data.
    """

    value_type = float
    entity = Person
    label = "North Carolina UI base-period wages"
    unit = USD
    definition_period = YEAR
    default_value = 0
    reference = (
        "https://www.ncleg.gov/EnactedLegislation/Statutes/HTML/BySection/Chapter_96/GS_96-14.1.html",
        "https://www.ncleg.gov/EnactedLegislation/Statutes/HTML/BySection/Chapter_96/GS_96-1.html",
        "http://reports.oah.state.nc.us/ncac/title%2004%20-%20commerce/chapter%2024%20-%20employment%20security/subchapter%20a/04%20ncac%2024a%20.0105.html",
        "https://www.law.cornell.edu/cfr/text/20/616.9",
        "https://www.law.cornell.edu/uscode/text/5/8502",
        "https://www.law.cornell.edu/uscode/text/5/8521",
    )
    defined_for = StateCode.NC
