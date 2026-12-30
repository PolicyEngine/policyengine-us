from policyengine_us.model_api import *


class ga_surplus_tax_rebate(Variable):
    value_type = float
    entity = TaxUnit
    label = "Georgia surplus tax rebate"
    documentation = (
        "One-time Georgia surplus refunds of 2021 liability (O.C.G.A. 48-7-20.2), "
        "2023 liability (48-7-20.3) and 2024 liability (48-7-20.4). PolicyEngine "
        "attributes each refund to the tax year whose liability it refunds through "
        "ga_refundable_credits. The amount is capped at income tax before credits "
        "and is zero in all other years. HB 1302's refund of 2020 tax is not modeled."
    )
    unit = USD
    definition_period = YEAR
    reference = (
        "https://www.legis.ga.gov/api/legislation/document/20232024/217823#page=2",
        "https://gov.georgia.gov/document/2025-signed-legislation/hb-112/download#page=2",
        "https://gov.georgia.gov/document/2026-signed-legislation/hb-1000/download#page=2",
    )
    defined_for = StateCode.GA
    # The three acts share one text apart from the years, so the citations below
    # to 48-7-20.2 also hold for 48-7-20.3 and 48-7-20.4.
    # Not modeled: the statutory eligibility conditions in O.C.G.A.
    # 48-7-20.2(a)-(b) - filing the liability year's return and the next year's
    # ((a), (b)(1)), the estate or trust exclusion ((a)(1)(C)), and
    # part-year/nonresident proration ((b)(2)) - are all treated as met for a
    # full-year Georgia tax unit.

    def formula(tax_unit, period, parameters):
        filing_status = tax_unit("filing_status", period)
        p = parameters(period).gov.states.ga.tax.income.credits.surplus_tax_rebate
        cap = p.amount[filing_status]
        # 48-7-20.2(b)(1)(A): capped at the Form 500 Line 16 liability (tax
        # before credits); it pays out past a zero balance due.
        line_16_tax = tax_unit("ga_income_tax_before_non_refundable_credits", period)
        # 48-7-20.2(a)(1)(A): a nonresident alien individual is not a qualified
        # taxpayer. The earned income rule of (a)(2) lifts only the bar of
        # (a)(1)(B), so it doesn't help a nonresident alien.
        # 48-7-20.2(a)(1)(B) and (a)(2): an individual claimed as a dependent
        # for the liability year is a qualified taxpayer only if that individual
        # had earned income in that year. The refund is credited to a qualified
        # taxpayer, so a joint return gets the joint amount while either spouse
        # qualifies.
        # The exclusion turns on an actual claim, not on being claimable.
        person = tax_unit.members
        filer = person("is_tax_unit_head_or_spouse", period)
        nonresident_alien = person("is_nonresident_alien", period)
        claimed = person("claimed_as_dependent_on_another_return", period)
        # Count positive wages or any self-employment source separately: a
        # business loss does not undo wages the filer earned. Farm profit and
        # a partner's net earnings sit outside self_employment_income.
        own_earnings = (
            (person("employment_income", period) > 0)
            | (person("self_employment_income", period) > 0)
            | (person("sstb_self_employment_income", period) > 0)
            | (person("farm_operations_income", period) > 0)
            | (person("partnership_self_employment_net_earnings", period) > 0)
        )
        qualified = tax_unit.any(filer & ~nonresident_alien & (~claimed | own_earnings))
        return min_(cap, line_16_tax) * qualified
