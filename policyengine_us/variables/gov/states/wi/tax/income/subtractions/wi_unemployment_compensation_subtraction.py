from policyengine_us.model_api import *


class wi_unemployment_compensation_subtraction(Variable):
    value_type = float
    entity = TaxUnit
    label = "Wisconsin unemployment compensation subtraction from federal AGI"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://docs.legis.wisconsin.gov/statutes/statutes/71/i/05/6/b/8",
        "https://uscode.house.gov/us/usc/119-118/t26/s85/",
        "https://www.revenue.wi.gov/TaxForms2021/2021-ScheduleSB-inst.pdf#page=3",
        "https://www.revenue.wi.gov/TaxForms2022/2022-ScheduleSB-Inst.pdf#page=2",
        "https://www.revenue.wi.gov/TaxForms2024/2024-ScheduleSB-Inst.pdf#page=2",
        # PDF pages 1-2; worksheet line 2 on page 2.
        "https://www.revenue.wi.gov/TaxForms2026/2026-ScheduleSB-Inst.pdf#page=1",
        # A dependent's own filing requirement
        "https://www.revenue.wi.gov/TaxForms2024/2024-Form1-Inst.pdf#page=3",
    )
    defined_for = StateCode.WI

    def formula(tax_unit, period, parameters):
        # Worksheet line 1 is the unemployment compensation in the filers'
        # federal AGI, which leaves out a tax unit dependent's; the dependent
        # reports their own on their own return.
        us_tuc = tax_unit_non_dep_add(
            tax_unit, period, ["taxable_unemployment_compensation"]
        )
        # Worksheet line 2: federal adjusted gross income from Form 1 line 3,
        # which includes the Schedule I adjustments.
        us_agi = tax_unit("wi_federal_agi", period)
        wi = parameters(period).gov.states.wi.tax.income
        p = wi.subtractions.unemployment_compensation.income_phase_out
        filing_status = tax_unit("filing_status", period)
        statuses = filing_status.possible_values
        nonjoint = (filing_status == statuses.SEPARATE) | (
            filing_status == statuses.HEAD_OF_HOUSEHOLD
        )
        # IRC 85(b)(3) as of December 31, 1985; Schedule SB worksheet box B.
        lived_with_spouse = tax_unit("wi_unemployment_lived_with_spouse", period)
        base_income = where(
            nonjoint & lived_with_spouse,
            p.base_if_married_lived_together,
            p.base[filing_status],
        )
        us_taxed_socsec = tax_unit("tax_unit_taxable_social_security", period)
        # Worksheet line 5: refunds in federal AGI (Schedule 1, line 1), which
        # Wisconsin does not tax.
        us_refunds = tax_unit_non_dep_add(tax_unit, period, ["salt_refund_income"])
        ucsub_income = base_income + us_taxed_socsec + us_refunds
        excess_inc = max_(0, us_agi - ucsub_income)
        tuc_limit = excess_inc * p.rate  # WI Unemploy Compen Worksheet, Line 8
        wi_tuc = min_(tuc_limit, us_tuc)
        return max_(0, us_tuc - wi_tuc)
