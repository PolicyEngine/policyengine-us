from policyengine_us.model_api import *


class ms_ui_gross_weekly_earnings(Variable):
    """Gross wages payable for a claimed week of total or part-total
    unemployment, used in the Miss. Code Ann. § 71-5-505(1) partial benefit
    reduction. Stored at the annual definition period but holds a single
    WEEKLY figure, assumed the same in every claimed week; each claimed week is
    assumed to be a week of less than full-time work (§ 71-5-11 Q(1); MDES
    Regulation 313.00). Exclude pay that does not reduce benefits: reserve
    "inactive duty training" or "unit training assembly" pay and jury duty pay
    (§ 71-5-505(1)), and vacation and holiday pay (Regulation 322.00). This is
    a direct input: PolicyEngine cannot derive weekly earnings during a claim
    from annual data. It defaults to zero, so the program is inert in
    microsimulation until supplied.
    """

    value_type = float
    entity = Person
    label = "Mississippi UI gross weekly earnings during a claimed week"
    unit = USD
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.MS
    reference = (
        # PDF pages 21, 85, 157, 164
        "https://mdes.ms.gov/media/456617/mdes_lawsandregulation_web_02152024.pdf#page=21",
        "https://mdes.ms.gov/unemployment-claims/benefit-information/properly-report-earnings/",
    )
