from policyengine_us.model_api import *


class hi_ui_high_quarter_wages(Variable):
    documentation = """
    Wages for insured work paid in the calendar quarter of the base period
    in which such wages were highest, per HRS § 383-22(b). The base period is
    the first four of the last five completed calendar quarters before the
    benefit year (HRS § 383-1). hi_ui_base_period_wages says which wages to
    enter, including on a claim that used the alternative base period or is
    based on federal service. Leave out wages already used to establish an
    earlier benefit year (HRS § 383-29(a), last paragraph; HAR § 12-5-23(a)).

    For a claim that continues past January 1, leave the new year out, and
    enter the day the benefit year began as a negative number. The amount then
    stays as it is. Without that day it grows with incomes, which can raise the
    weekly benefit amount. For a 53-week claim that runs past two New Years,
    enter it for the second year too.

    PolicyEngine cannot derive quarterly wages from annual data, so this is a
    direct input rather than a computed value; populate it through the
    household calculator, test fixtures or a reform. Defaults to zero, so it is
    inert in microsimulation until supplied.
    """

    value_type = float
    entity = Person
    label = "Hawaii UI high quarter wages"
    unit = USD
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.HI
    reference = (
        # HRS § 383-22(b): weekly benefit amount from high-quarter wages
        "https://data.capitol.hawaii.gov/hrscurrent/Vol07_Ch0346-0398/HRS0383/HRS_0383-0022.htm",
        # HRS § 383-1: base period
        "https://data.capitol.hawaii.gov/hrscurrent/Vol07_Ch0346-0398/HRS0383/HRS_0383-0001.htm",
        # HRS § 383-29(a): wages already used
        "https://data.capitol.hawaii.gov/hrscurrent/Vol07_Ch0346-0398/HRS0383/HRS_0383-0029.htm",
        # HAR § 12-5-23(a): wages already used
        "https://labor.hawaii.gov/ui/files/2013/01/AdminRuleCh5-Title12.pdf#page=15",
        "https://labor.hawaii.gov/ui/files/2013/01/AdminRuleCh5-Title12.pdf#page=16",
        # Federal service on a claim based on it
        "https://www.law.cornell.edu/uscode/text/5/8502",
        "https://www.law.cornell.edu/uscode/text/5/8521",
    )
