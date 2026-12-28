from policyengine_us.model_api import *


class wa_pte_combined_disposable_income(Variable):
    value_type = float
    entity = TaxUnit
    unit = USD
    definition_period = YEAR
    label = (
        "Washington Senior/Disabled Property Tax Exemption combined disposable income"
    )
    defined_for = StateCode.WA
    documentation = (
        "The claimant's and spouse's disposable income plus what "
        "wa_pte_cotenant_disposable_income reports for resident co-owners and "
        "for a spouse or domestic partner whose income is outside the "
        "claimant's return, less the claimant's and spouse's own medical "
        "expenses or the standard deduction."
    )
    reference = (
        "https://app.leg.wa.gov/RCW/default.aspx?cite=84.36.383",
        "https://app.leg.wa.gov/WAC/default.aspx?cite=458-16A-120",
        # WAC 458-16A-100(7): combined disposable income and its deductions.
        "https://app.leg.wa.gov/WAC/default.aspx?cite=458-16A-100",
        "https://dor.wa.gov/sites/default/files/2022-02/PTExemption_Senior.pdf#page=2",
    )

    def formula(tax_unit, period, parameters):
        p = parameters(
            period
        ).gov.states.wa.dor.property_tax_exemption.senior_disabled.income
        # RCW 84.36.383(2), (7) and WAC 458-16A-120(2) count the
        # claimant, spouse/domestic partner and occupying cotenants.
        # Use non-dependent tax-unit members as the claimant/spouse proxy
        # for person-level sources; cotenant income is reported separately.
        own_income = tax_unit_non_dep_add(tax_unit, period, p.sources)
        cotenant_income = tax_unit("wa_pte_cotenant_disposable_income", period)
        income = own_income + cotenant_income
        # RCW 84.36.383(2); WAC 458-16A-100(7): only what the claimant or the
        # spouse/domestic partner pays for their own items is deducted.
        itemized = tax_unit_non_dep_add(tax_unit, period, p.deductions.sources)
        # ESSB 6162 (RCW 84.36.383(14)) lets the claimant elect the standard
        # deduction in place of the itemized medical basket. The per-claimant
        # amount applies once, plus an additional amount if filing jointly
        # (proxying spouse or domestic partner cohabitation).
        is_joint = tax_unit("tax_unit_is_joint", period)
        standard = p.deductions.standard_amount * (1 + is_joint)
        return income - max_(itemized, standard)
