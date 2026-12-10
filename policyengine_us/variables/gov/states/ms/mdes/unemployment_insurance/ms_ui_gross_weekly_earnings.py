from policyengine_us.model_api import *


class ms_ui_gross_weekly_earnings(Variable):
    """Gross wages payable for a claimed week of total or part-total
    unemployment, used in the Miss. Code Ann. § 71-5-505(1) partial benefit
    reduction. Stored at the annual definition period but holds a single
    WEEKLY figure: one representative week of unemployment as § 71-5-11 Q
    defines it (under Q(1), no services and no wages payable for the week, or
    less than full-time work with wages payable below the weekly benefit
    amount plus $40; under Q(4), also a qualifying week of partly paid
    official administrative leave), applied to every claimed week, the waiting
    week included. Claims whose weeks have different earnings are not modeled.

    Allocate earnings to weeks by the statute's shift-start rule: "the date of
    commencing a shift shall determine the week for which the earnings are
    deducted" (§ 71-5-505(1)), whenever they are paid. MDES's earnings page
    tells claimants instead to report wages for the hours worked within each
    week (source-conflict candidate us-ms:ui-earnings-week-shift-start).

    Count wages payable with respect to the week, as § 71-5-11 R(1) defines
    wages: "all remuneration for personal services, including commissions and
    bonuses", payments in lieu of regular wages, and dismissal payments the
    employer is legally required to make (only those it is not legally
    required to make are excluded). Include the gross amount of voluntary
    payments for partial wage substitution, which § 71-5-11 Q(1) says are
    reported "to be treated as wages", and the compensation received for a
    qualifying week of partly paid official administrative leave, which Q(5)
    requires the individual to report. Exclude pay that does not reduce
    benefits: reserve "inactive duty training" or "unit training assembly"
    pay and jury duty pay (§ 71-5-505(1)), and vacation and holiday pay
    (Regulation 322.00). MDES's earnings-reporting page also tells claimants
    to leave out bonus and severance pay; the input follows the statute
    (source-conflict candidate us-ms:ui-reportable-earnings-exclusions).

    This is a direct input: PolicyEngine cannot derive weekly earnings during
    a claim from annual data. It defaults to zero, so the program is inert in
    microsimulation until supplied.
    """

    value_type = float
    entity = Person
    label = "Mississippi UI gross weekly earnings during a claimed week"
    unit = USD
    definition_period = YEAR
    # Candidate: us-ms:ui-reportable-earnings-exclusions
    # Candidate: us-ms:ui-earnings-week-shift-start
    default_value = 0
    defined_for = StateCode.MS
    reference = (
        # PDF pages 21-23, 85, 157, 164
        "https://mdes.ms.gov/media/456617/mdes_lawsandregulation_web_02152024.pdf#page=21",
        "https://mdes.ms.gov/unemployment-claims/benefit-information/properly-report-earnings/",
    )
