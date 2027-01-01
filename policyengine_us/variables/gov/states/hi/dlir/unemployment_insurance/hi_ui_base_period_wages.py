from policyengine_us.model_api import *


class hi_ui_base_period_wages(Variable):
    documentation = """
    Total wages for insured work paid during the base period, used in the
    HRS § 383-29(a)(5) test of at least 26 times the weekly benefit amount.
    The base period is the first four of the last five completed calendar
    quarters before the benefit year (HRS § 383-1); wages are defined in HRS
    § 383-10.
    - If the state used the alternative base period, the four completed
      quarters just before the benefit year (HRS § 383-1), enter that period's
      wages here and in hi_ui_high_quarter_wages, and count its quarters in
      hi_ui_quarters_with_wages.
    - Leave out wages already used to establish an earlier benefit year (HRS
      § 383-29(a), last paragraph; HAR § 12-5-23(a)). This can come up when the
      earlier claim used the alternative base period.
    - Leave out work that Hawaii's unemployment insurance law does not cover,
      with one exception: on a claim based on federal civilian or military
      service, include the service assigned to Hawaii (5 U.S.C. §§ 8502(b) and
      8521). hi_ui says which military amount to enter.
    - For a claim that continues past January 1, leave the new year out, and
      enter the day the benefit year began as a negative number. The amount
      then stays as it is. Without that day it grows with incomes. For a
      53-week claim that runs past two New Years, enter it for the second
      year too.

    PolicyEngine cannot derive quarterly wages from annual data, so this is a
    direct input rather than a computed value; populate it through the
    household calculator, test fixtures or a reform. Defaults to zero, so it is
    inert in microsimulation until supplied.
    """

    value_type = float
    entity = Person
    label = "Hawaii UI base period wages"
    unit = USD
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.HI
    reference = (
        # HRS § 383-29(a): base period wages test, and wages already used
        "https://data.capitol.hawaii.gov/hrscurrent/Vol07_Ch0346-0398/HRS0383/HRS_0383-0029.htm",
        # HRS § 383-1: base period
        "https://data.capitol.hawaii.gov/hrscurrent/Vol07_Ch0346-0398/HRS0383/HRS_0383-0001.htm",
        # HRS § 383-10: wages
        "https://data.capitol.hawaii.gov/hrscurrent/Vol07_Ch0346-0398/HRS0383/HRS_0383-0010.htm",
        # HAR § 12-5-23(a): wages already used
        "https://labor.hawaii.gov/ui/files/2013/01/AdminRuleCh5-Title12.pdf#page=15",
        "https://labor.hawaii.gov/ui/files/2013/01/AdminRuleCh5-Title12.pdf#page=16",
        # Federal service on a claim based on it
        "https://www.law.cornell.edu/uscode/text/5/8502",
        "https://www.law.cornell.edu/uscode/text/5/8521",
    )
