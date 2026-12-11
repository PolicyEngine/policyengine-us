from policyengine_us.model_api import *


class wi_unemployment_lived_with_spouse(Variable):
    value_type = bool
    entity = TaxUnit
    definition_period = YEAR
    label = "Married and lived with spouse during the tax year for Wisconsin unemployment compensation taxation"
    documentation = (
        "For a married taxpayer not filing jointly, including a married head "
        "of household, set to true if they were married at the close of the "
        "tax year for tax purposes and lived with their spouse at any time "
        "during the year. Temporary absences from a shared home do not count "
        "as living apart. Defaults to cohabitating_spouses, which is false "
        "when not supplied. Set directly for spouses who lived together "
        "earlier in the year but no longer cohabit. Without residence "
        "information, the model retains the prior $12,000 nonjoint base."
    )
    reference = (
        "https://docs.legis.wisconsin.gov/statutes/statutes/71/i/05/6/b/8",
        "https://www.govinfo.gov/content/pkg/CFR-2024-title26-vol2/xhtml/CFR-2024-title26-vol2-sec1-85-1.html",
        "https://www.revenue.wi.gov/TaxForms2026/2026-ScheduleSB-Inst.pdf#page=1",
    )

    def formula(tax_unit, period, parameters):
        return tax_unit("cohabitating_spouses", period)
