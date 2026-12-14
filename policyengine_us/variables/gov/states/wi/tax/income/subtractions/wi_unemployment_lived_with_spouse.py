from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi.eligibility.resources.deemed._ssi_spouses import (
    _ssi_spouse_index,
)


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
        "as living apart. Defaults to true when the spouses share a household "
        "and marital unit, when cohabitating_spouses is true, or when a "
        "separated filer reports that they did not live apart for the last "
        "six months. Otherwise defaults to false, which keeps the "
        "$12,000 base. A filer under a decree of divorce or separate "
        "maintenance is unmarried at the close of the year, so it also "
        "defaults to false for them. Set directly for other spouses who lived "
        "together earlier in the year."
    )
    reference = (
        "https://docs.legis.wisconsin.gov/statutes/statutes/71/i/05/6/b/8",
        "https://www.govinfo.gov/content/pkg/CFR-2024-title26-vol2/xhtml/CFR-2024-title26-vol2-sec1-85-1.html",
        "https://www.revenue.wi.gov/TaxForms2026/2026-ScheduleSB-Inst.pdf#page=1",
    )

    def formula(tax_unit, period, parameters):
        person = tax_unit.members
        filer = person("is_tax_unit_head_or_spouse", period)
        separated = tax_unit.any(filer & person("is_separated", period))
        # A decree makes the filer unmarried for the whole year, even if the
        # spouses shared a home before it.
        unmarried_by_decree = tax_unit.any(
            filer & person("is_separated_under_decree", period)
        )
        # True by default for a separated filer, so false means they reported
        # sharing a home during the last six months.
        lived_apart = tax_unit("eitc_spouses_lived_apart_last_six_months", period)
        shared_home_before_separating = separated & ~lived_apart
        # Spouses can share a household and marital unit across tax units.
        has_resident_spouse = _ssi_spouse_index(person, period) >= 0
        lived_together = (
            tax_unit("cohabitating_spouses", period)
            | tax_unit.any(filer & has_resident_spouse)
            | shared_home_before_separating
        )
        return lived_together & ~unmarried_by_decree
