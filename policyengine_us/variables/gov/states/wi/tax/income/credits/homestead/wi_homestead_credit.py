from policyengine_us.model_api import *


class wi_homestead_credit(Variable):
    value_type = float
    entity = TaxUnit
    label = "Wisconsin homestead credit"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://www.revenue.wi.gov/TaxForms2021/2021-Form1f.pdf#page=3",
        "https://www.revenue.wi.gov/TaxForms2021/2021-Form1-Inst.pdf#page=27",
        "https://www.revenue.wi.gov/TaxForms2022/2022-Form1f.pdf#page=3",
        "https://www.revenue.wi.gov/TaxForms2022/2022-Form1-Inst.pdf#page=28",
        "https://docs.legis.wisconsin.gov/misc/lfb/informational_papers/january_2023/0002_individual_income_tax_informational_paper_2.pdf",
        # Wis. Stat. 71.54(3): the qualified credit minimum.
        "https://docs.legis.wisconsin.gov/statutes/statutes/71.pdf#page=153",
        # Table B, first row: a line 18 amount of .01 to 10 gives a credit of 10.
        "https://www.revenue.wi.gov/TaxForms2026/2026-ScheduleH-Inst.pdf#page=26",
    )
    defined_for = "wi_homestead_eligible"

    def formula(tax_unit, period, parameters):
        p = parameters(period).gov.states.wi.tax.income.credits
        uncapped_ptax = tax_unit("wi_homestead_property_tax", period)
        capped_ptax = min_(p.homestead.property_tax.max, uncapped_ptax)
        # Schedule H, Schedule 3, lines 3-6: prorate after applying the cap.
        months = tax_unit("wi_homestead_works_months", period)
        remaining = MONTHS_IN_YEAR - clip(months, 0, MONTHS_IN_YEAR)
        capped_ptax = capped_ptax * remaining / MONTHS_IN_YEAR
        hincome = tax_unit("wi_homestead_income", period)
        phase_out_start = p.homestead.phase_out.start
        phase_out_rate = p.homestead.phase_out.rate
        phase_out = max_(0, hincome - phase_out_start) * phase_out_rate
        credit = max_(0, capped_ptax - phase_out) * p.homestead.rate
        # A credit above zero but below the minimum is raised to the minimum.
        return where(credit > 0, max_(credit, p.homestead.minimum), 0)
