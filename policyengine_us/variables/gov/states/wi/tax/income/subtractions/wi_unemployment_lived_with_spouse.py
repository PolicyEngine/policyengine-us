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
        "as living apart. Defaults to true when cohabitating_spouses is true, "
        "or when a separated filer reports that they did not live apart for "
        "the last six months. Otherwise defaults to false, which keeps the "
        "$12,000 base. Set directly for other spouses who lived together "
        "earlier in the year."
    )
    reference = (
        "https://docs.legis.wisconsin.gov/statutes/statutes/71/i/05/6/b/8",
        "https://www.govinfo.gov/content/pkg/CFR-2024-title26-vol2/xhtml/CFR-2024-title26-vol2-sec1-85-1.html",
        "https://www.revenue.wi.gov/TaxForms2026/2026-ScheduleSB-Inst.pdf#page=1",
    )

    def formula(tax_unit, period, parameters):
        person = tax_unit.members
        separated = tax_unit.any(
            person("is_tax_unit_head_or_spouse", period)
            & person("is_separated", period)
        )
        # True by default for a separated filer, so false means they reported
        # sharing a home during the last six months.
        lived_apart = tax_unit("eitc_spouses_lived_apart_last_six_months", period)
        shared_home_before_separating = separated & ~lived_apart
        return tax_unit("cohabitating_spouses", period) | shared_home_before_separating
