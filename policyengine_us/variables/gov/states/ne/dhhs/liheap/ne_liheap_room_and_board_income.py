from policyengine_us.model_api import *


class ne_liheap_room_and_board_income(Variable):
    value_type = float
    entity = Person
    definition_period = YEAR
    unit = USD
    label = "Nebraska LIHEAP income from roomers and boarders"
    documentation = (
        "The part of rental_income that comes from roomers and boarders, which "
        "Nebraska counts as earned income. roomer_income and boarder_income are "
        "payments the household also enters in rental_income, so this moves "
        "that part of rental_income from unearned to earned income and does not "
        "add to the total."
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
        # The payments are gross and rental_income can be net of the cost of
        # doing business, so the lesser amount is the part that counts. Boarder
        # payments entered as self-employment income instead are earned already
        # and are not in rental_income.
        payments = max_(person("roomer_income", period), 0) + max_(
            person("boarder_income", period), 0
        )
        return min_(payments, max_(person("rental_income", period), 0))
