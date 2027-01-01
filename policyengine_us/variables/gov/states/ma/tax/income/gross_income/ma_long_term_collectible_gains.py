from policyengine_us.model_api import *


class ma_long_term_collectible_gains(Variable):
    value_type = float
    entity = TaxUnit
    label = "MA long-term gains on collectibles before capital loss offsets"
    documentation = (
        "The collectible gains included in Massachusetts Schedule D line 11 "
        "and moved to Schedule B. Use collectibles_gain_or_loss for amounts "
        "before offsets against other gains and losses. When only the "
        "federal Schedule D line 18 memo is available, a positive memo "
        "is increased by the reported losses that were netted against it. "
        "A zero federal memo cannot identify gains fully offset federally."
    )
    unit = USD
    definition_period = YEAR
    reference = (
        "https://malegislature.gov/Laws/GeneralLaws/PartI/TitleIX/Chapter62/Section2",
        "https://www.mass.gov/doc/2025-schedule-d-long-term-capital-gains-and-losses-excluding-collectibles-and-pre-1996-installment-sales/download#page=1",
    )
    defined_for = StateCode.MA

    def formula_2002(tax_unit, period, parameters):
        # Schedule D line 12 transfers gains to Schedule B. Collectible
        # losses stay with the other long-term losses in Schedule D. A tax
        # unit dependent's gains and losses are on the dependent's own return.
        person = tax_unit.members
        filer = ~person("is_tax_unit_dependent", period)
        before_offsets = person("collectibles_gain_or_loss", period)
        federal_memo = person("long_term_capital_gains_on_collectibles", period)
        reported_gain = tax_unit.sum(filer * max_(0, before_offsets))
        net_federal_gain = tax_unit.sum(
            filer * where(before_offsets == 0, max_(0, federal_memo), 0)
        )
        # Reconstruct a positive federal memo before the identifiable
        # offsets so they can be applied in Massachusetts' order.
        short_term_loss = max_(
            0, -tax_unit_non_dep_add(tax_unit, period, ["short_term_capital_gains"])
        )
        carryover = max_(
            0,
            tax_unit_non_dep_add(
                tax_unit, period, ["total_long_term_capital_loss_carryover"]
            ),
        )
        return reported_gain + where(
            net_federal_gain > 0, net_federal_gain + short_term_loss + carryover, 0
        )
