from policyengine_us.model_api import *


class ok_529_plan_deduction(Variable):
    value_type = float
    entity = TaxUnit
    label = "Oklahoma deduction for contributions to 529 plans"
    unit = USD
    definition_period = YEAR
    documentation = (
        "Its parameters sit under agi/subtractions, but it feeds Oklahoma's adjustments to "
        "Oklahoma adjusted gross income (ok_adjustments), not its subtractions "
        "from federal adjusted gross income."
    )
    reference = (
        "https://www.oscn.net/applications/oscn/DeliverDocument.asp?CiteID=553297",
        "https://oklahoma.gov/content/dam/ok/en/tax/documents/resources/rules-and-policies/agency-rules/2026/Chapter50-Income-2026.pdf#page=63",
        # 2026 Form 511 instructions, Schedule 511-C line C3
        "https://oklahoma.gov/content/dam/ok/en/tax/documents/forms/individuals/current/511-Pkt.pdf#page=20",
    )
    defined_for = StateCode.OK

    def formula(tax_unit, period, parameters):
        p = parameters(period).gov.states.ok.tax.income.agi.subtractions.plan_529
        contributions = tax_unit("investment_in_529_plan", period)
        filing_status = tax_unit("filing_status", period)
        cap = p.cap[filing_status]
        return min_(contributions, cap)
