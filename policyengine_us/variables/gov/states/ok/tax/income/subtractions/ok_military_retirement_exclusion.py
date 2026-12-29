from policyengine_us.model_api import *


class ok_military_retirement_exclusion(Variable):
    value_type = float
    entity = TaxUnit
    label = "Oklahoma military retirement exclusion"
    unit = USD
    definition_period = YEAR
    documentation = (
        "Despite the subtractions folder, this feeds Oklahoma's adjustments to "
        "Oklahoma adjusted gross income (ok_adjustments), not its subtractions "
        "from federal adjusted gross income."
    )
    reference = (
        # OAC 710:50-15-49(g)
        "https://oklahoma.gov/content/dam/ok/en/tax/documents/resources/rules-and-policies/agency-rules/2026/Chapter50-Income-2026.pdf#page=53",
        # 68 O.S. 2358(E)(17)
        "https://www.oscn.net/applications/oscn/DeliverDocument.asp?CiteID=553297",
        # 2025 Form 511 instructions, Chart B (filing requirements for dependents)
        # and Schedule 511-A line 4
        # PDF pages 5, 17
        "https://oklahoma.gov/content/dam/ok/en/tax/documents/forms/individuals/past-year/2025/511-Pkt-2025.pdf#page=5",
        # 2026 Form 511 instructions, Chart B and Schedule 511-A line 4
        # PDF pages 5, 15
        "https://oklahoma.gov/content/dam/ok/en/tax/documents/forms/individuals/current/511-Pkt.pdf#page=5",
    )
    defined_for = StateCode.OK

    def formula(tax_unit, period, parameters):
        p = parameters(
            period
        ).gov.states.ok.tax.income.agi.subtractions.military_retirement
        person = tax_unit.members
        military_retirement_benefits = person("military_retirement_income", period)

        adjust_military_retirement_amount = military_retirement_benefits * p.rate
        capped_exclusion_amount = max_(p.floor, adjust_military_retirement_amount)
        # Dependents' income is not in federal AGI; they report it on their
        # own return.
        head_or_spouse = person("is_tax_unit_head_or_spouse", period)
        return tax_unit.sum(
            min_(military_retirement_benefits, capped_exclusion_amount) * head_or_spouse
        )
