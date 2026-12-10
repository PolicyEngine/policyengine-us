from policyengine_us.model_api import *


class mt_ui_gross_weekly_earnings(Variable):
    """Countable gross wages attributable to one representative week of
    unemployment, used for the partial payment under MCA 39-51-2202 and the
    earnings limit under 39-51-2101(1)(b)(ii). Enter gross pay (before taxes)
    for the week, as DLI tells claimants to report it, including pay for hours
    worked, paid time off, vacation or sick leave used, payments for attending
    training, holiday pay for the week of the holiday, tips, and the value of
    room, board or other non-cash pay. DLI has claimants report commissions,
    bonuses and cash-outs of accrued leave in the week the employer issues
    them instead; the model does not allocate such payments to weeks. Leave
    out earnings from jury duty and National Guard weekend drill pay, which
    DLI says "do not have to be reported", and the employee expense
    reimbursements or allowances that 39-51-201(25)(b)(ii) excludes from wages
    "as set forth in department rules". At a $400 weekly benefit amount, $80
    of covered wages plus $100 of drill pay should be entered as $80 (payment
    $400), not $180 (payment $360).

    Stored at the annual definition period but holds a single WEEKLY figure,
    applied to every payable week. With uneven weekly earnings one average
    figure can misstate the total: see mt_ui. This is a direct input
    PolicyEngine cannot derive from annual data; populate via test fixtures
    or reform. Defaults to zero, so it is inert in microsimulation until
    supplied.
    """

    value_type = float
    entity = Person
    label = "Montana UI countable gross weekly earnings"
    unit = USD
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.MT
    reference = (
        "https://mca.legmt.gov/bills/mca/title_0390/chapter_0510/part_0220/section_0020/0390-0510-0220-0020.html",
        "https://mca.legmt.gov/bills/mca/title_0390/chapter_0510/part_0210/section_0010/0390-0510-0210-0010.html",
        "https://mca.legmt.gov/bills/mca/title_0390/chapter_0510/part_0020/section_0010/0390-0510-0020-0010.html",
        # PDF pages 16-17
        "https://uid.dli.mt.gov/_docs/claims-processing/claimant-handbook.pdf#page=16",
    )
