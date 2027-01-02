from policyengine_us.model_api import *
from policyengine_us.tools.own_entries import reported
from policyengine_us.variables.gov.irs.tax.federal_income.capital_gains.filer_schedule_d_lines import (
    filer_schedule_d_lines,
)


def capital_gains_filers(person, period, federal):
    """Identify the Arizona and Washington filers within Schedule D totals."""
    head = person("is_tax_unit_head", period)
    spouse = person("is_tax_unit_spouse", period)
    # A sibling's explicit false can fill a missing head flag with false.
    # Keep the federal filer when only one possible head remains.
    missing = ~person.tax_unit.any(head)
    if missing.any():
        candidate = federal & ~spouse & ~reported(person, "is_tax_unit_head", period)
        head = head | (missing & candidate & (person.tax_unit.sum(candidate) == 1))
    marital_unit = person.marital_unit.reference_entity.members_entity_id
    with_head = marital_unit == person.tax_unit.max(where(head, marital_unit, -1))
    filer = federal & (
        head | (spouse & (with_head | person("is_related_to_head_or_spouse", period)))
    )
    # A marital unit can span separate returns. Count only intact pairs
    # of nondependents on this return, two members per qualifying pair.
    couple = person.marital_unit
    unit = person.tax_unit.reference_entity.members_entity_id
    pair = (
        (couple.nb_persons() == 2)
        & (couple.min(unit) == couple.max(unit))
        & ~couple.any(person("is_tax_unit_dependent", period))
    )
    # JOINT is the first filing_status condition. Use it directly for
    # blanks to avoid evaluating unrelated filing tests in earlier years.
    tax_unit = person.tax_unit.reference_entity
    joint = tax_unit("tax_unit_married", period)
    entered = reported(tax_unit, "filing_status", period)
    if entered.any():
        status = tax_unit("filing_status", period)
        joint = where(entered, status == status.possible_values.JOINT, joint)
    together = pair & ~couple.any(person("is_separated", period))
    joint = tax_unit.project(joint) | (together & ~tax_unit.project(entered))

    # A child's false can mask either role. If the default head is also
    # the reported spouse, the partner can still be the missing head.
    blank_spouse = ~reported(person, "is_tax_unit_spouse", period)
    unique_pair = ~person.tax_unit.any(head) & (person.tax_unit.sum(pair) == 2)
    blank_head = ~reported(person, "is_tax_unit_head", period)
    head_is_spouse = person.tax_unit.any(head & spouse)
    inferred = (with_head & (blank_spouse | (blank_head & head_is_spouse))) | (
        unique_pair & (blank_head | blank_spouse)
    )
    filer = filer | (joint & pair & inferred)

    def denied(name):
        return reported(person, name, period) & ~person(name, period)

    ruled_out = (denied("is_tax_unit_head") & denied("is_tax_unit_spouse")) | denied(
        "is_tax_unit_head_or_spouse"
    )
    # A negative spouse answer alone does not identify the default head
    # as the only filer among related adults.
    unnamed = (
        ~person.tax_unit.any(~blank_head)
        & person.tax_unit.any(~blank_spouse)
        & ~person.tax_unit.any(spouse)
        & ~tax_unit.project(entered)
        & ~person.tax_unit.any(person("is_separated", period))
    )
    filer = filer | (
        federal & unnamed & ~ruled_out & person("is_related_to_head_or_spouse", period)
    )
    return where(person.tax_unit.any(filer), filer, federal & ~ruled_out)


def washington_adjusted_gains(tax_unit, period, line_15):
    """Remove nonfilers' sales and distributions, then filers' signed exemptions."""
    person = tax_unit.members
    federal = on_federal_return(person, period)
    filer = capital_gains_filers(person, period, federal)
    # Schedule D can include related nondependents who have neither role.
    sales = person("long_term_capital_gains", period).astype(np.float64)
    distributions = max_(0, person("non_sch_d_capital_gains", period))
    other = tax_unit.sum((federal & ~filer) * (sales + distributions))
    # RCW 82.87.020(1)(a) and (h) take exempt gains and losses out.
    exempt = person("long_term_capital_gains_exempt_from_wa_capital_gains_tax", period)
    return line_15 - other - tax_unit.sum(filer * exempt.astype(np.float64))


def capital_gains_deductions(tax_unit, period, gains, p):
    """Return the standard and charitable deductions and whether rates are shared."""
    gifts = tax_unit("wa_qualified_charitable_donations", period)
    total = add(tax_unit, period, ["total_charitable_donations"])
    if has_input_for_period(
        tax_unit.simulation, "wa_qualified_charitable_donations", period
    ):
        gifts = where(gifts >= 0, gifts, total)
    else:
        gifts = total

    person = tax_unit.members
    couple = person.marital_unit
    status = tax_unit("filing_status", period)
    separate = status == status.possible_values.SEPARATE
    registered = couple("wa_registered_domestic_partner", period)
    head = person("is_tax_unit_head", period)
    candidate = head & (tax_unit.project(separate) | registered)
    linked = candidate & (couple.nb_persons() == 2) & (couple.sum(candidate) == 2)

    def combined(amount):
        return tax_unit.sum(linked * couple.sum(tax_unit.project(amount)))

    share = tax_unit("wa_capital_gains_deduction_share", period)
    if not has_input_for_period(
        tax_unit.simulation, "wa_capital_gains_deduction_share", period
    ):
        share = np.full_like(share, -1)
    reported = (combined((share >= 0) & (share <= 1)) == 2) & np.isclose(
        combined(share), 1
    )
    # RCW 82.87.060(1) gives spouses one standard deduction. Without reported
    # shares, divide it by their gains so that none of it is lost.
    gains = max_(gains, 0).astype(np.float64)
    couple_gains = combined(gains)
    by_gains = gains / where(couple_gains > 0, couple_gains, 1)
    shared = tax_unit.any(linked)
    fraction = where(shared, where(reported, share, by_gains), 1)
    standard = p.deductions.standard * fraction
    pooled = shared & p.combine_activity
    qualified = where(pooled, combined(gifts), gifts)
    charity = p.deductions.charitable
    deduction = min_(max_(0, qualified - charity.exemption), charity.cap)
    return standard, deduction * where(pooled, fraction, 1), pooled


class wa_capital_gains_tax(Variable):
    value_type = float
    dtype = np.float64
    entity = TaxUnit
    label = "Washington capital gains tax"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.WA
    reference = (
        "https://app.leg.wa.gov/RCW/default.aspx?cite=82.87.020",  # (1), (3)
        "https://app.leg.wa.gov/RCW/default.aspx?cite=82.87.060",
        "https://app.leg.wa.gov/RCW/default.aspx?cite=82.87.080",
        "https://app.leg.wa.gov/RCW/default.aspx?cite=82.87.120",
        "https://dor.wa.gov/taxes-rates/other-taxes/capital-gains-tax/frequently-asked-questions-about-washingtons-capital-gains-tax",
    )

    def formula(tax_unit, period, parameters):
        in_effect = parameters(period).gov.states.wa.tax.income.in_effect
        if in_effect:
            p = parameters(period).gov.states.wa.tax.income.capital_gains
            # The tax is on each individual's (and spouses' combined) long-term
            # capital gains from the federal return. A tax unit dependent's
            # gains are on the dependent's own return. Schedule D line 15
            # includes capital gain distributions from mutual funds, which the
            # Department of Revenue counts too.
            lines = filer_schedule_d_lines(tax_unit, period)
            ltcg = washington_adjusted_gains(tax_unit, period, lines.line_15)
            standard, charity, pooled = capital_gains_deductions(
                tax_unit, period, ltcg, p
            )
            taxable_ltcg = max_(0, ltcg - charity - standard)
            if p.rate.flat_applies:
                return taxable_ltcg * p.rate.flat
            # Apply the rate threshold once. Attribute the combined tax in
            # proportion to each return's remaining taxable gains.
            person = tax_unit.members
            head = person("is_tax_unit_head", period)
            total = person.marital_unit.sum(tax_unit.project(taxable_ltcg))
            base = where(pooled, tax_unit.sum(head * total), taxable_ltcg)
            weight = where(pooled, taxable_ltcg / where(base > 0, base, 1), 1)
            return p.rate.incremental.calc(base) * weight
        return 0
