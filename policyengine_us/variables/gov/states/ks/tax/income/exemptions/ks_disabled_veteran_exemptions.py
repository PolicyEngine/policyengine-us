from policyengine_us.model_api import *


class ks_disabled_veteran_exemptions(Variable):
    value_type = float
    entity = TaxUnit
    label = "Kansas disabled veteran exemptions"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://www.kslegislature.gov/li/b2025_26/statute/079_000_0000_chapter/079_032_0000_article/079_032_0121_section/079_032_0121_k/",
        "https://www.kslegislature.gov/li/b2025_26/statute/079_000_0000_chapter/079_032_0000_article/079_032_0121b_section/079_032_0121b_k/",
        "https://www.ksrevenue.gov/pdf/ip23.pdf#page=6",
        "https://www.ksrevenue.gov/pdf/ip26.pdf#page=6",
    )
    defined_for = StateCode.KS

    def formula(tax_unit, period, parameters):
        p = parameters(period).gov.states.ks.tax.income.exemptions.disabled_veteran
        # One additional exemption for each qualifying disabled veteran on the
        # return (K.S.A. 79-32,121(b), 79-32,121b(b)(2)).
        veterans = add(
            tax_unit, period, ["ks_disabled_veteran_exemptions_eligible_person"]
        )
        return veterans * p.base
