from policyengine_us.model_api import *


class mo_property_tax_credit(Variable):
    value_type = float
    entity = TaxUnit
    label = "Missouri property tax credit"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://revisor.mo.gov/main/OneSection.aspx?section=135.030&bid=6439",
        "https://revisor.mo.gov/main/OneSection.aspx?section=135.030&bid=57542",
        "https://dor.mo.gov/forms/Property%20Tax%20Claim%20Chart_2025.pdf#page=1",
        # PDF pages 1-7 (owned and occupied 1-4, rented 5-7)
        "https://dor.mo.gov/forms/MO-PTS%20Claim%20Chart_2026.pdf#page=1",
        # PDF pages 1-7 (owned and occupied 1-4, rented 5-7)
        "https://dor.mo.gov/forms/MO-PTC%20Claim%20Chart_2026.pdf#page=1",
        # PDF pages 50-56 (owned and occupied 50-53, rented 54-56)
        "https://dor.mo.gov/forms/MO-1040%20Instructions_2026.pdf#page=50",
    )
    defined_for = "mo_ptc_taxunit_eligible"

    def formula(tax_unit, period, parameters):
        p = parameters(period).gov.states.mo.tax.income.credits.property_tax
        # Qualifying payment: 20% of gross rent (capped) plus property taxes,
        # subject to the combined property tax limit, per RSMo 135.010(7) and
        # 135.030.
        rent = add(tax_unit, period, ["rent"])
        rent_equivalent = min_(
            rent * p.property_tax_rent_ratio, p.rent_property_tax_limit
        )
        property_tax = add(tax_unit, period, ["real_estate_taxes"])
        payment = min_(
            rent_equivalent + min_(property_tax, p.property_tax_limit),
            p.property_tax_limit,
        )
        # DOR forms round entries half-up to whole dollars before table lookup.
        payment = np.floor(payment + 0.5)
        net_income = np.floor(tax_unit("mo_ptc_net_income", period) + 0.5)
        base = p.phase_out.threshold
        step = p.phase_out.step
        # RSMo 135.030.2-3: income at or below the minimum base receives the
        # actual capped payment; above it, the credit comes from the
        # director's table, which accumulates 1/16% per income increment (up
        # to the maximum rate), computes at the midpoints of each property
        # tax and income increment, and rounds to the nearest whole dollar.
        # Taking an increment's midpoint as its top less half a step (1,537.50
        # for the 1,526-1,550 column, 14,547.50 for the 14,301-14,795 row)
        # reproduces every published chart cell, except the 2026 charts' flat
        # last row (see the income increments below). With the column's
        # whole-dollar midpoint (1,538) the charts are $1 below the nearest
        # dollar.
        # Candidate: us-mo:property-tax-credit-top-income-row until registered.
        increments = np.ceil(max_(net_income - base, 0) / step)
        # From 2026 the rate reaches its 2% maximum at increment 32 (income
        # 29,646-30,140). The 2026 charts stop there and print one row for
        # 29,646 up to the income limit, computed at that increment's
        # midpoint. RSMo 135.030.3(2) keeps the $495 income increments and
        # their midpoints up to the maximum upper limit, so each further
        # increment raises the phaseout amount at the same 2% rate.
        rate = min_(increments * p.phase_out.rate, p.phase_out.max_rate)
        # The final income increment is clipped at the upper income limit.
        income_limit = tax_unit("mo_ptc_income_limit", period)
        bracket_bottom = base + (increments - 1) * step
        bracket_top = min_(base + increments * step, income_limit)
        income_midpoint = (bracket_bottom + bracket_top) / 2
        phase_out = rate * income_midpoint
        # Property tax increments end on multiples of the increment width
        # (1-25, 26-50, ...), as in the 2026 rented chart's columns
        # 1,026-1,050 and 1,051-1,075; the statute sets no other anchor.
        width = p.phase_out.payment_increment
        increment_top = np.ceil(payment / width) * width
        # The renters' top column (1,051-1,075 in 2026) runs past the $1,055
        # rent-equivalent cap; the chart computes that column at the cap.
        # Renter-only units use the rent-equivalent cap.
        cap = where(property_tax > 0, p.property_tax_limit, p.rent_property_tax_limit)
        payment_midpoint = min_(increment_top - width / 2, cap)
        # Candidate: us-mo:property-tax-credit-rounding until registered.
        table_credit = max_(np.floor(payment_midpoint - phase_out + 0.5), 0)
        return where(increments == 0, payment, table_credit)
