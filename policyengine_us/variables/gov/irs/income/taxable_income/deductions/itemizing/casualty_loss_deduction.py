from policyengine_us.model_api import *


class casualty_loss_deduction(Variable):
    value_type = float
    entity = TaxUnit
    label = "Casualty loss deduction"
    unit = USD
    definition_period = YEAR
    reference = (
        # 26 U.S.C. 165 (2024 Code)
        "https://www.govinfo.gov/link/uscode/26/165?type=usc&year=mostrecent&link-type=html",
        # P.L. 119-21, section 70109: the 165(h)(5) limit after 2025
        "https://www.govinfo.gov/content/pkg/PLAW-119publ21/pdf/PLAW-119publ21.pdf#page=93",
        # 2017 Form 4684, lines 10-18
        "https://www.irs.gov/pub/irs-prior/f4684--2017.pdf#page=1",
        # IRS Publication 547 (2017), $100 Rule
        "https://www.irs.gov/pub/irs-prior/p547--2017.pdf#page=10",
    )

    def formula(tax_unit, period, parameters):
        p = parameters(period).gov.irs.deductions.itemized.casualty
        # A dependent's own loss belongs on the dependent's return.
        loss = tax_unit_non_dep_add(tax_unit, period, ["casualty_loss"])
        # 26 U.S.C. 165(h)(1) reduces each casualty by $100 (Form 4684
        # line 11). A joint return is one individual for the $100 rule
        # (165(h)(4)(B)). The model records one loss amount per person, not
        # separate casualty events, so the return's losses are treated as one
        # casualty and the reduction applies once.
        reduced_loss = max_(loss - p.per_casualty_reduction, 0)
        # 165(h)(2)(A): the rest is allowed above 10% of adjusted gross income
        # (Form 4684 line 17).
        positive_agi = tax_unit("positive_agi", period)
        amount_over_floor = max_(reduced_loss - positive_agi * p.floor, 0)
        return p.active * amount_over_floor
