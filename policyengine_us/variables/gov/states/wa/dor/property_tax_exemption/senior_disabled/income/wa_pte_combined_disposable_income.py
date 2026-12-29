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
        person = tax_unit.members
        dependent = person("is_tax_unit_dependent", period)
        claimant = dependent & person("wa_pte_claimant", period)
        reported_partner = person("wa_pte_is_spouse_or_domestic_partner", period)
        partner = dependent & reported_partner
        include = claimant | partner
        filing_partner = ~dependent & reported_partner & person.tax_unit.any(claimant)
        # Use the return only when it contains no unrelated filer.
        use_filers = ~tax_unit.any(claimant) | (
            tax_unit.any(filing_partner) & ~tax_unit.any(~dependent & ~filing_partner)
        )
        separate_share = filing_partner & person.tax_unit.any(
            ~dependent & ~filing_partner
        )
        filer_income = tax_unit_non_dep_add(tax_unit, period, p.sources)
        filer_costs = tax_unit_non_dep_add(tax_unit, period, p.deductions.sources)

        # Replace return-level amounts with each dependent's own amounts.
        # Their AGI still nets losses: loss_ald belongs to the filers.
        filer_sources = {
            "adjusted_gross_income",
            "loss_ald",
            "wa_pte_tax_exempt_social_security",
        }
        personal_sources = [name for name in p.sources if name not in filer_sources]
        dependent_income = add(
            person,
            period,
            [
                "dependent_adjusted_gross_income",
                "dependent_tax_exempt_social_security",
                *personal_sources,
            ],
        )
        partner_income = (
            person("adjusted_gross_income_person", period)
            + person("loss_ald_person", period)
            + person("social_security", period)
            - person("taxable_social_security", period)
            + add(person, period, personal_sources)
        )
        income = (
            use_filers * filer_income
            + tax_unit.sum(include * dependent_income)
            + tax_unit.sum(separate_share * partner_income)
            + tax_unit("wa_pte_cotenant_disposable_income", period)
        )
        costs = add(person, period, p.deductions.sources)
        itemized = use_filers * filer_costs + tax_unit.sum(
            (include | separate_share) * costs
        )
        # RCW 84.36.383(14): one additional deduction for a spouse or partner.
        joint = use_filers & tax_unit("tax_unit_is_joint", period)
        couple = joint | tax_unit.any((partner & ~claimant) | filing_partner)
        standard = p.deductions.standard_amount * (1 + couple)
        return income - max_(itemized, standard)
