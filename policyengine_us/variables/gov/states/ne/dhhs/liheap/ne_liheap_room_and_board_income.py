from policyengine_us.model_api import *


class ne_liheap_room_and_board_income(Variable):
    value_type = float
    entity = Person
    definition_period = YEAR
    unit = USD
    label = "Nebraska LIHEAP income from roomers and boarders"
    documentation = (
        "Nebraska LIHEAP takes gross roomer and boarder receipts out of net "
        "rent. With costs and other rental property, too much income can get "
        "the 20% earned income disregard. Any nonzero self-employment income "
        "is assumed to include boarder payments, so boarder rent gets no "
        "disregard if that business is unrelated. Nebraska's boarder costs "
        "(at least the SNAP maximum allotment for the boarders under 475 NAC "
        "3-002.04(C)(ii), page 39) are not applied."
    )
    defined_for = StateCode.NE
    reference = (
        # 475 NAC 3-002.02(A)(ii), text in effect from July 28, 2026 (page 28).
        "https://rules.nebraska.gov/api/fileStorage/GetAsByteArray/chapter-pdfs/475%20NAC%203%20%2807-28-2026%29.pdf#page=28",
        # 475 NAC 3-002.04(C), income from boarders (pages 38-39).
        "https://rules.nebraska.gov/api/fileStorage/GetAsByteArray/chapter-pdfs/475%20NAC%203%20%2807-28-2026%29.pdf#page=38",
        # 475 NAC 3-002.02(A)(ii), text in effect for FY2026 (page 33).
        "https://rules.nebraska.gov/api/fileStorage/GetAsByteArray/historical-chapter-pdfs/475%20NAC%203%20(09-17-2024)-202607280000.pdf#page=33",
    )

    def formula(person, period, parameters):
        boarder = max_(person("boarder_income", period), 0)
        # Net business income can be smaller than gross receipts, even negative.
        already_earned = person("self_employment_income", period) != 0
        payments = max_(person("roomer_income", period), 0) + where(
            already_earned, 0, boarder
        )
        # Gross payments can exceed rent net of expenses.
        return min_(payments, max_(person("rental_income", period), 0))
