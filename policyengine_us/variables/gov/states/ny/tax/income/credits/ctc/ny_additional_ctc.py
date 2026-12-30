from policyengine_us.model_api import *


class ny_additional_ctc(Variable):
    value_type = float
    entity = TaxUnit
    label = "New York additional Empire State Child Credit"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://www.nysenate.gov/legislation/laws/TAX/606",  # (c-1)(4)(A)
        # Payment tables for 2021 and 2023 returns.
        "https://web.archive.org/web/20221020033542/https://www.tax.ny.gov/pit/child-earned-payments.htm#estimate",
        "https://www.tax.ny.gov/pit/empire-child-credit-payments.htm",
    )
    defined_for = StateCode.NY

    def formula(tax_unit, period, parameters):
        agi = tax_unit("ny_recomputed_federal_agi", period)
        p = parameters(period).gov.states.ny.tax.income.credits.ctc.additional
        # The payment tables for 2021 and 2023 returns begin "less than
        # $10,000: 100%" without a lower limit, but the scale gives nothing
        # below its first threshold of zero. No table was found for other years.
        if period.start.year in (2021, 2023):
            agi = max_(agi, 0)
        match = p.amount.calc(agi)
        base_ctc = tax_unit("ny_ctc", period)
        credit_amount = base_ctc * match
        credit_above_min = credit_amount >= p.min_credit_value
        return credit_above_min * credit_amount
