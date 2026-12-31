from policyengine_us.model_api import *


class mt_ui_gross_weekly_earnings(Variable):
    documentation = """
    Countable gross wages attributable to one representative week of
    unemployment, used for the partial payment under MCA 39-51-2202 and the
    earnings limit under 39-51-2101(1)(b)(ii). Enter gross pay (before taxes)
    for the week, including pay for hours worked, paid time off, vacation or
    sick leave used, payments for attending training, and holiday pay for the
    week of the holiday. Count tips or other gratuities only "to the extent
    that the tips or gratuities are documented by the employee to the employer
    for tax purposes", as MCA 39-51-201(25)(a)(iii) defines wages. DLI's
    claimant handbook lists tips among the earnings to report without that
    qualification; this input follows the statute. Include room, board or
    other noncash pay at the cash value ARM 24.40.403 sets: for room and
    board, at least $130 a week for full room and board, $60 a week or $3 a
    meal for meals, and $70 a week for a room, unless the employment contract
    sets an equal or greater value; for other noncash pay, its market value.
    DLI has claimants report commissions and bonuses in the week the employer
    issues them. When employment continues, that issued-week rule also applies
    to a cash-out of accrued leave; the model does not allocate such payments
    to weeks. Leave out earnings from jury duty and National Guard weekend
    drill pay, which DLI says "do not have to be reported", and the employee
    expense reimbursements or allowances that 39-51-201(25)(b)(ii) excludes
    from wages "as set forth in department rules". At a $400 weekly benefit
    amount, $80 of covered wages plus $100 of drill pay should be entered as
    $80 (payment $400), not $180 (payment $360), and $100 of covered wages
    plus $19 of tips not documented to the employer should be entered as $100
    (payment $400), not $119 (payment $390.50).

    Stored at the annual definition period but holds a single WEEKLY figure,
    applied to every payable week. If earnings differ from week to week, count
    each paid week's earnings as at least a quarter of the weekly benefit
    amount and enter the average of those figures: at a $400 weekly benefit
    amount, weeks with $0 and $300 count as $100 and $300, so enter $200. A
    plain average would pay too much: see mt_ui. For a claim that continues
    past January 1, enter the new year's amount even if it has not changed.
    Left out, it grows with incomes. This is a direct input PolicyEngine cannot
    derive from annual data; populate via test fixtures or reform. Zero, the
    default, means no earnings.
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
        # PDF page 28
        "https://dli.mt.gov/_docs/rules/24-40-414pro-arm.pdf#page=28",
        # ARM 24.40.403, cash value for wage calculation
        "https://rules.mt.gov/browse/collections/aec52c46-128e-4279-9068-8af5d5432d74/policies/35c05488-803c-4b1c-8a94-53aa7a9d9ae4",
    )
