from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.tax.income.non_refundable_credit_cap import (
    state_non_refundable_credit_limit,
)


class ok_eitc(Variable):
    value_type = float
    entity = TaxUnit
    label = "Oklahoma EITC"
    unit = USD
    definition_period = YEAR
    reference = (
        # 2025 Form 511-EIC
        "https://oklahoma.gov/content/dam/ok/en/tax/documents/forms/individuals/past-year/2025/511-EIC-2025.pdf",
        # 2026 Form 511-EIC
        "https://oklahoma.gov/content/dam/ok/en/tax/documents/forms/individuals/current/511-EIC.pdf#page=1",
        # 2026 Form 511 instructions, line 28 and Schedule 511-G
        # PDF pages 13, 23
        "https://oklahoma.gov/content/dam/ok/en/tax/documents/forms/individuals/current/511-Pkt.pdf#page=13",
        # 68 O.S. 2357.43, Oklahoma earned income tax credit
        "https://www.oscn.net/applications/oscn/DeliverDocument.asp?CiteID=407197",
        # HB 2962 (Laws 2021, c. 493) enrolled - restored refundability from 2022
        "https://www.oklegislature.gov/cf_pdf/2021-22%20ENR/hB/HB2962%20ENR.PDF",
    )
    defined_for = StateCode.OK
    documentation = """
    Oklahoma Earned Income Tax Credit (EITC).

    Oklahoma provides a state EITC equal to 5% of the federal EITC amount.
    From tax year 2022 it uses FROZEN 2020 federal EITC parameters rather
    than current year parameters. This is a unique feature of Oklahoma's
    EITC.

    Per 68 O.S. Section 2357.43, as amended by HB 2962: from tax year 2022
    the Oklahoma credit is calculated using the federal EITC parameters that
    were in effect for tax year 2020. Through tax year 2021 it is 5% of the
    federal credit allowed for that year.

    Refundability history:
    - 2002-2015: Refundable (original enactment, Laws 2001, c. 383)
    - 2016-2021: Non-refundable (Laws 2016, c. 341 sec. 1)
    - 2022-present: Refundable (HB 2962, Laws 2021, c. 493 sec. 2)

    When the credit is listed as non-refundable for the period, the
    tentative amount is capped at the remaining Oklahoma tax liability
    after credits that appear earlier in the nonrefundable ordering.
    """

    def formula(tax_unit, period, parameters):
        us_agi = tax_unit("adjusted_gross_income", period)
        ok_agi = tax_unit("ok_agi", period)
        # The 2026 Form 511 packet (PDF page 23) prorates through Schedule
        # 511-G only when Oklahoma AGI is less than federal AGI, so the ratio
        # is 100% otherwise. OAC 710:50-15-90(c) caps the ratio at 100% and
        # sets it for negative AGI: 0% when Oklahoma AGI is negative and less
        # than federal AGI, 100% when federal AGI is negative and not more than
        # Oklahoma AGI (2026 OAC 710:50, PDF pages 79-80:
        # https://oklahoma.gov/content/dam/ok/en/tax/documents/resources/rules-and-policies/agency-rules/2026/Chapter50-Income-2026.pdf#page=79).
        # With Oklahoma AGI below federal AGI and not negative, federal AGI is
        # positive and the ratio falls below 100%.
        prorates = ok_agi < us_agi
        ratio = np.divide(
            ok_agi,
            us_agi,
            out=np.ones_like(us_agi, dtype=float),
            where=prorates & (us_agi > 0),
        )
        prorate = where(prorates, where(ok_agi < 0, 0, ratio), 1)
        federal_eitc = tax_unit("ok_federal_eitc", period)
        p = parameters(period).gov.states.ok.tax.income.credits
        tentative = prorate * p.earned_income.eitc_fraction * federal_eitc
        # Laws 2016, c. 341 made the credit non-refundable; HB 2962 (Laws
        # 2021, c. 493) restored refundability effective 2022-01-01. When
        # non-refundable, cap at the remaining liability after credits
        # preceding ok_eitc in the ordered nonrefundable list.
        if "ok_eitc" in p.nonrefundable:
            remaining_tax = state_non_refundable_credit_limit(
                tax_unit,
                period,
                p.nonrefundable,
                "ok_income_tax_before_credits",
                "ok_eitc",
            )
            return min_(tentative, remaining_tax)
        return tentative
