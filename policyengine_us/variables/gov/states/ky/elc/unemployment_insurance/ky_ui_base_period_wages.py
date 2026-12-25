from policyengine_us.model_api import *


class ky_ui_base_period_wages(Variable):
    value_type = float
    entity = Person
    label = "Kentucky UI base period wages"
    documentation = """
    Gross wages paid in the base period, the high quarter included, for work
    that Kentucky's unemployment insurance law covers. The base period is the
    first four of the last five completed calendar quarters before the benefit
    year (KRS 341.090).
    - Lump sums that are wages, leave pay included: spread them over the
      periods they cover (KRS 341.090(4)).
    - Vacation and sick leave pay: include it. If a payment covers no
      particular period, as when unused leave is cashed out, use the quarter
      in which it was paid. That is the model's choice. The state Supreme
      Court has said in passing that accumulated leave payments "do count as
      wages, in the quarter paid" (No. 2010-SC-000252-DG, note 1), but it did
      not discuss the rule on lump sums.
    - Federal civilian or military service: on a claim based on it, include the
      service assigned to Kentucky. ky_ui says which military amount to enter.
    - Other states' wages: on a combined-wage claim that Kentucky pays, include
      the ones transferred to Kentucky. Leave out wages that another state
      already used to set up a benefit year (20 C.F.R. § 616.9(b)(1)).
    - An earlier Kentucky claim: take nothing out for it. A benefit year lasts
      53 weeks instead of 52 when two base periods would otherwise share a
      quarter (KRS 341.090(3)). Wages paid between the earlier base period and
      the earlier claim belong here if they fall in this base period.
    - A claim that continues past January 1: enter the same amount again for
      the new year. Left out, it grows with incomes, which can raise the weekly
      benefit amount.

    This is a direct input: PolicyEngine cannot derive it from annual income
    data. It defaults to zero.
    """
    unit = USD
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.KY
    reference = (
        "https://apps.legislature.ky.gov/law/statutes/statute.aspx?id=32243#page=1",
        "https://apps.legislature.ky.gov/law/statutes/statute.aspx?id=32243#page=2",
        # No. 2010-SC-000252-DG
        "https://cases.justia.com/kentucky/supreme-court/2010-sc-000252-dg.pdf#page=2",
        "https://www.law.cornell.edu/cfr/text/20/616.9",
    )
