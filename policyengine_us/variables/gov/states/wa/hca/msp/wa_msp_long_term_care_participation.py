from policyengine_us.model_api import *


class wa_msp_long_term_care_participation(Variable):
    value_type = float
    entity = Person
    label = "Washington MSP long-term care client participation"
    definition_period = MONTH
    defined_for = StateCode.WA
    unit = USD
    reference = "https://app.leg.wa.gov/wac/default.aspx?cite=182-517-0100"
    documentation = """
    Monthly client participation in the cost of Medicaid long-term care under WAC
    182-513-1380, 182-515-1509 or 182-515-1514. Enter the participation owed by this
    applicant. The facility’s full rate and the applicant’s other medical bills do
    not measure this amount. The model subtracts it at every tier, as WAC
    182-517-0100(3)(d)(i) provides for income under that section.

    The approved State Plan Amendment WA-24-0018-2 also exempts unearned income
    withheld for income taxes or otherwise beyond the applicant’s control,
    disregards Census Bureau wages, and, for QMB and SLMB only, excludes amounts
    spent on medical expenses. The model applies none of these three
    methodologies.
    """
