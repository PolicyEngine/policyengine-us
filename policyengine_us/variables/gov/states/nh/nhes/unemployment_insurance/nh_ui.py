from policyengine_us.model_api import *


class nh_ui(Variable):
    """Annual New Hampshire regular Unemployment Insurance benefit.

    Not modeled: the alternate base period; non-monetary eligibility and
    disqualifications; pension, severance, workers' compensation, and other
    offsets; Extended Benefits and training extensions; work sharing; detailed
    allocation of special wage payments; the RSA 282-A:14 I(b) rule that a
    claimant seeking only part-time work is partially unemployed only in a
    week of fewer than 20 hours. RSA 282-A:25 I sets the maximum benefit
    amount per benefit year; this variable applies it per calendar year. The
    statutory waiting week is unpaid and is deducted, but under RSA 282-A:31
    I(i) does not reduce the maximum benefit amount.

    Microsimulation limitation: the wage and quarter inputs default to zero and
    are not imputed, so this program is inert in dataset runs unless supplied.
    """

    value_type = float
    entity = Person
    label = "New Hampshire Unemployment Insurance"
    unit = USD
    definition_period = YEAR
    defined_for = "nh_ui_monetarily_eligible"
    reference = (
        "https://gc.nh.gov/rsa/html/XXIII/282-A/282-A-25.htm",
        "https://gc.nh.gov/rsa/html/XXIII/282-A/282-A-31.htm",
        "https://mm.nh.gov/files/uploads/nhes/documents/nhes0188.pdf#page=12",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.nh.nhes.unemployment_insurance
        weekly_payable = person("nh_ui_weekly_payable", period)
        maximum_benefit = person("nh_ui_maximum_benefit_amount", period)
        weeks_claimed = max_(person("weeks_unemployed", period), 0)
        weeks_paid = max_(weeks_claimed - p.waiting_weeks, 0)
        # RSA 282-A:25 I caps benefits at a dollar Maximum Benefits amount, not
        # a number of weeks, so partial claimants can claim beyond 26 weeks
        # until that dollar MBA is exhausted.
        return min_(weekly_payable * weeks_paid, maximum_benefit)
