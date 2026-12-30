from policyengine_us.model_api import *
from policyengine_us.variables.gov.irs.income.taxable_income.adjusted_gross_income.irs_gross_income.irs_gross_income import (
    unrelated_gross_income,
)
from policyengine_us.variables.gov.irs.income.taxable_income.adjusted_gross_income.irs_gross_income.social_security.dependent_taxable_ss_magi import (
    BUSINESS_LOSS_SOURCES,
)


def annual_amount(entity, name, period):
    # Recover cents from each stored amount before combining annual sources.
    return np.round(entity(name, period).astype(np.float64), 2)


def annual_total(entity, names, period):
    total = 0
    for name in names:
        total = total + annual_amount(entity, name, period)
    return total


def dependent_losses(person, period, irs):
    # Match dependent_income_and_deductions on each dependent's own return.
    if "loss_ald" in irs.social_security.taxability.income.revoked_deductions:
        return 0
    sources = irs.gross_income.sources
    separate = person("dependent_lives_with_spouse", period)
    limits = irs.ald.loss
    threshold = where(separate, limits.max["SEPARATE"], limits.max["SINGLE"])
    profits = 0
    losses = 0
    for name in BUSINESS_LOSS_SOURCES:
        if name in sources:
            amount = annual_amount(person, name, period)
            profits = profits + max_(0, amount)
            losses = losses + max_(0, -amount)
    allowed = min_(losses, profits + threshold)
    if "capital_gains" in sources:
        gains = annual_amount(person, "capital_gains", period)
        if "non_sch_d_capital_gains" in sources:
            gains = gains + max_(
                0, annual_amount(person, "non_sch_d_capital_gains", period)
            )
        cap = limits.capital.max
        allowed = allowed + min_(
            max_(0, -gains), where(separate, cap["SEPARATE"], cap["SINGLE"])
        )
    return allowed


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

    dtype = np.float64

    def formula(tax_unit, period, parameters):
        p = parameters(
            period
        ).gov.states.wa.dor.property_tax_exemption.senior_disabled.income
        # RCW 84.36.383(2), (7) and WAC 458-16A-120(2) count the
        # claimant, spouse/domestic partner and occupying cotenants.
        person = tax_unit.members
        dependent = person("is_tax_unit_dependent", period)
        # Unrelated nonfilers aren't on the return, as in irs_gross_income.
        on_return = on_federal_return(person, period)
        claimant = dependent & person("wa_pte_claimant", period)
        reported_partner = person("wa_pte_is_spouse_or_domestic_partner", period)
        partner = dependent & reported_partner
        include = claimant | partner
        filing_partner = ~dependent & reported_partner & person.tax_unit.any(claimant)
        # Use the return only when it contains no unrelated filer.
        use_filers = ~tax_unit.any(claimant) | (
            tax_unit.any(filing_partner) & ~tax_unit.any(on_return & ~filing_partner)
        )
        separate_share = filing_partner & person.tax_unit.any(
            on_return & ~filing_partner
        )
        irs = parameters(period).gov.irs
        sources = without_repealed_deductions(parameters, period, p.sources)
        # The repeal helper removes the components but not the aggregate.
        if "loss_ald" not in irs.ald.deductions:
            sources = [name for name in sources if name != "loss_ald"]
        filer_sources = {
            "adjusted_gross_income",
            "loss_ald",
            "wa_pte_tax_exempt_social_security",
        }
        personal_sources = [name for name in sources if name not in filer_sources]
        personal = annual_total(person, personal_sources, period)
        return_sources = [name for name in sources if name in filer_sources]
        filer_income = annual_total(tax_unit, return_sources, period)
        filer_income = filer_income + tax_unit.sum(on_return * personal)
        dependent_income = personal + annual_total(
            person,
            ["dependent_adjusted_gross_income", "dependent_tax_exempt_social_security"],
            period,
        )
        partner_income = (
            personal
            + annual_total(
                person, ["adjusted_gross_income_person", "social_security"], period
            )
            - annual_amount(person, "taxable_social_security", period)
        )
        # An unrelated partner's own income and deductions are off this return.
        # Losses never reduce this gross income, so none need restoring.
        unrelated = unrelated_nonfiler(person, period)
        own_gross = unrelated_gross_income(person, period, parameters)
        partner_income = (
            partner_income
            + np.round(own_gross.astype(np.float64), 2)
            - unrelated
            * annual_amount(person, "above_the_line_deductions_person", period)
        )
        if "loss_ald" in sources:
            dependent_income = dependent_income + dependent_losses(person, period, irs)
            partner_income = partner_income + annual_amount(
                person, "loss_ald_person", period
            )
        income = (
            use_filers * filer_income
            + tax_unit.sum(include * dependent_income)
            + tax_unit.sum(separate_share * partner_income)
            + annual_amount(tax_unit, "wa_pte_cotenant_disposable_income", period)
        )
        costs = annual_total(person, p.deductions.sources, period)
        count_costs = (
            include | filing_partner | (on_return & ~person.tax_unit.any(claimant))
        )
        itemized = tax_unit.sum(count_costs * costs)
        rent = annual_amount(tax_unit, "wa_pte_qualifying_room_rent", period)
        itemized = itemized + min_(max_(0, rent), p.deductions.room_rent_limit)
        # RCW 84.36.383(14): one additional deduction for a spouse or partner.
        joint = use_filers & tax_unit("tax_unit_is_joint", period)
        couple = joint | tax_unit.any((partner & ~claimant) | filing_partner)
        standard = p.deductions.standard_amount * (1 + couple)
        return np.round(income - max_(itemized, standard), 2)
