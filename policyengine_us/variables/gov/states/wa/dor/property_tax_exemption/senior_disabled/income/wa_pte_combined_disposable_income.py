from policyengine_us.model_api import *
from policyengine_us.variables.gov.irs.income.taxable_income.adjusted_gross_income.irs_gross_income.irs_gross_income import (
    own_gross_income,
)
from policyengine_us.variables.gov.irs.income.taxable_income.adjusted_gross_income.irs_gross_income.social_security.dependent_taxable_ss_magi import (
    BUSINESS_LOSS_SOURCES,
    amount_in_whole_cents,
)
from policyengine_us.variables.gov.states.de.dss.poc.de_poc_countable_income import (
    reported,
)


def annual_amount(entity, name, period):
    # Recover cents from each stored amount before combining annual sources.
    return np.round(entity(name, period).astype(np.float64), 2)


def annual_total(entity, names, period, total=0):
    # Round only the sum. AGI and untaxed benefits split one amount, so each can
    # hold a fraction of a cent.
    for name in names:
        total = total + entity(name, period).astype(np.float64)
    return np.round(total, 2)


def taxable_benefits_in_agi(p, agi, benefits):
    # IRC 86 for one filer, solved for the taxable part that the AGI already holds.
    base = p.threshold.base.main["SINGLE"]
    adjusted = p.threshold.adjusted_base.main["SINGLE"]
    combined = agi + p.combined_income_ss_fraction * benefits
    cap = p.rate.base.benefit_cap * benefits
    rate = p.rate.base.excess
    lower = min_(cap, rate * max_(0, combined - base) / (1 + rate))
    bracket = min_(cap, p.rate.additional.bracket * (adjusted - base))
    rate = p.rate.additional.excess
    upper = (rate * (combined - adjusted) + bracket) / (1 + rate)
    upper = min_(p.rate.additional.benefit_cap * benefits, upper)
    return where(combined - lower <= adjusted, lower, upper)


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
            loss = max_(0, -amount)
            if name == "rental_income":
                # A loss suspended under IRC 469 never lowered the AGI.
                suspended = "dependent_suspended_rental_loss"
                suspended = annual_amount(person, suspended, period)
                loss = max_(0, loss - max_(0, suspended))
            losses = losses + loss
    allowed = min_(losses, profits + threshold)
    if "capital_gains" in sources:
        gains = annual_amount(person, "capital_gains", period)
        if "non_sch_d_capital_gains" in sources:
            gains = gains + max_(
                0, annual_amount(person, "non_sch_d_capital_gains", period)
            )
        cap = limits.capital.max
        # An entered marital status sets the IRC 1211(b) limit in the AGI.
        status = person("dependent_marital_status", period)
        values = status.possible_values
        separate = where(
            status == values.UNSPECIFIED, separate, status == values.MARRIED
        )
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
        personal = sum(annual_amount(person, name, period) for name in personal_sources)
        return_sources = [name for name in sources if name in filer_sources]
        # Wages less contributions can be a cent off in 32 bits, and so can the AGI
        # that is calculated from them. An entered AGI stands.
        wages = "irs_employment_income"
        cents = amount_in_whole_cents(person, period, parameters, wages)
        cents = cents - person(wages, period)
        agi = "adjusted_gross_income"
        agi_entered = reported(tax_unit, agi, period)
        agi_cents = ~agi_entered * tax_unit.sum(on_return * cents)
        filer_income = annual_total(tax_unit, return_sources, period, agi_cents)
        filer_income = filer_income + tax_unit.sum(on_return * personal)
        dependent_income = personal + annual_total(
            person,
            ["dependent_adjusted_gross_income", "dependent_tax_exempt_social_security"],
            period,
        )
        # Add up each partner's own sources. Stored AGI is zero for a partner
        # who is off this return. Taxable benefits can include a resident's, so
        # replace them with all of the partner's own benefits.
        own_gross = (
            own_gross_income(person, period, parameters)
            - person("taxable_social_security", period)
            + cents
        )
        # Benefits that only the return's totals hold are the partner's. Another
        # family's entry can store one part as 0 here, so the gross total counts too.
        # Five cents allow for 32-bit rounding.
        own = max_(0, annual_amount(person, "social_security", period))
        ss = ["tax_unit_taxable_social_security", "wa_pte_tax_exempt_social_security"]
        gross = "tax_unit_social_security_for_taxability"
        total = annual_amount(tax_unit, gross, period)
        rest = max_(total, annual_total(tax_unit, ss, period))
        rest = rest - tax_unit.sum(~dependent * own)
        filer = person("is_tax_unit_head_or_spouse", period)
        benefits = own + filer * tax_unit.project(rest * (rest > 0.05))
        own_agi = (
            np.round(own_gross, 2)
            + benefits
            - annual_amount(person, "above_the_line_deductions_person", period)
        )
        # An entered AGI stands: the partner's own, or the return's less the others'
        # gross income. If only another family entered one, it is stored as 0 here and
        # doesn't count. The benefits that the AGI leaves out are added. Without gross
        # benefits, the AGI holds the entered taxable part.
        name = "adjusted_gross_income_person"
        own_entered = reported(person, name, period)
        others = tax_unit.sum(~filing_partner * person("irs_gross_income", period))
        rest = tax_unit.project(annual_amount(tax_unit, agi, period) - others)
        entered = where(own_entered, annual_amount(person, name, period), rest)
        interest = person("tax_exempt_interest_income", period)
        p_ss = irs.social_security.taxability
        taxable = taxable_benefits_in_agi(p_ss, entered + interest, benefits)
        taxed = min_(benefits, tax_unit.project(annual_amount(tax_unit, ss[0], period)))
        taxable = where((own > 0) | tax_unit.project(total > 0), taxable, taxed)
        entered = entered + benefits - taxable
        use_entered = own_entered | (filer & tax_unit.project(agi_entered))
        partner_income = personal + where(use_entered, entered, own_agi)
        if "loss_ald" in sources:
            dependent_income = dependent_income + dependent_losses(person, period, irs)
            partner_income = partner_income + annual_amount(
                person, "loss_ald_person", period
            )
        use_filers = ~tax_unit.any(claimant)
        income = (
            use_filers * filer_income
            + tax_unit.sum(filing_partner * partner_income)
            + tax_unit.sum(include * dependent_income)
            + annual_amount(tax_unit, "wa_pte_cotenant_disposable_income", period)
        )
        costs = sum(
            annual_amount(person, name, period) for name in p.deductions.sources
        )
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
