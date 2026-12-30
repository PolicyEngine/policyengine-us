from policyengine_us.model_api import *


class filer_can_be_refunded_restricted_credits(Variable):
    value_type = bool
    entity = TaxUnit
    definition_period = YEAR
    label = "Filer's status allows refunds of the restricted tax credits"
    documentation = (
        "Whether the filer, or either spouse on a joint return, is a US "
        "citizen, US national or qualified alien, so that the part of the "
        "earned income, child and American Opportunity tax credits beyond "
        "their tax can be refunded. True where no credit is restricted."
    )
    reference = (
        "https://public-inspection.federalregister.gov/2026-26208.pdf#page=77",
        "https://uscode.house.gov/us/usc/t8/s1611/",
        "https://uscode.house.gov/us/usc/t8/s1641/",
    )

    def formula(tax_unit, period, parameters):
        if not parameters(period).gov.irs.credits.refund_requires_qualified_status:
            return True
        # 26 CFR 1.32-4(b)(4): one qualifying spouse is enough on a joint return.
        # The model has no separate status for US nationals.
        person = tax_unit.members
        qualifies = person("is_citizen_or_legal_immigrant", period)
        head = person("is_tax_unit_head", period)
        spouse = person("is_tax_unit_spouse", period)
        joint = tax_unit("tax_unit_is_joint", period)
        return tax_unit.any(head & qualifies) | (
            joint & tax_unit.any(spouse & qualifies)
        )
