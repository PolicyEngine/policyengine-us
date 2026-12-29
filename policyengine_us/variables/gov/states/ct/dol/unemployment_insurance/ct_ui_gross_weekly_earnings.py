from policyengine_us.model_api import *


class ct_ui_gross_weekly_earnings(Variable):
    documentation = """
    Total remuneration payable to the claimant for services during a week
    of partial unemployment, per Conn. Gen. Stat. § 31-229, which limits
    partial unemployment to "any week of less than full-time work"; a week of
    full-time work is not a week in weeks_unemployed. It includes any
    holiday pay for the week and self-employment earnings actually received or
    payable for the week. Stored at the annual definition period but holds a
    single WEEKLY figure, assumed constant across every week claimed.
    PolicyEngine cannot derive weekly earnings from annual data, so this is a
    direct input rather than a computed value; populate it through the
    household calculator or a reform. Defaults to zero, so it is inert in
    microsimulation until supplied.
    """

    value_type = float
    entity = Person
    label = "Connecticut UI gross weekly earnings"
    unit = USD
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.CT
    reference = ("https://www.cga.ct.gov/current/pub/chap_567.htm#sec_31-229",)
