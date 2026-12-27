from policyengine_us.model_api import *


class il_ui_dependent_allowance(Variable):
    documentation = """
    Weekly allowance for a dependent spouse or one or more dependent children.

    Marital and tax-unit membership proxy for the support and relationship
    tests. A spouse with no entered Illinois base-period wages is treated as
    monetarily ineligible and therefore as a dependent nonworking spouse,
    whatever the spouse earns; the claimant's share of the spouse's support
    is not checked.

    A spouse who fails only the § 607(B) test for a later benefit year is not a
    nonworking spouse, because § 401(I)(C) looks only to § 500(E). A parent who
    fails only that test does not keep the child allowance from the other
    parent: as the model reads § 401(I)(C), only a parent "allowed benefits
    with respect to a week" does.
    """

    value_type = float
    entity = Person
    label = "Illinois UI weekly dependent allowance"
    unit = USD
    definition_period = YEAR
    defined_for = "il_ui_monetarily_eligible"
    reference = (
        "https://ftp.ilga.gov/ILCS/Ch%200820/Act%200405/082004050K401.html",
        "https://ides.illinois.gov/faqs/job-seekers/claiming-dependents-cli101l.html",
        "https://ides.illinois.gov/content/dam/soi/en/web/ides/ides_forms_and_publications/CLI110L.pdf#page=19",
        "https://ftp.ilga.gov/ILCS/Ch%200820/Act%200405/082004050K607.html",
    )

    def formula_2026(person, period, parameters):
        p = parameters(period).gov.states.il.ides.unemployment_insurance
        marital_unit = person.marital_unit
        # § 401(I)(C): a nonworking spouse is ineligible by reason of § 500(E),
        # the statutory wage tests alone, without the wage-record check.
        spouse_unit_eligible = marital_unit.members("il_ui_meets_wage_tests", period)
        has_dependent_spouse = (marital_unit.nb_persons() == 2) & (
            marital_unit.sum(spouse_unit_eligible) == 1
        )

        tax_unit = person.tax_unit
        is_head = person("is_tax_unit_head", period)
        is_spouse = person("is_tax_unit_spouse", period)
        is_adult_claimant = is_head | is_spouse

        member_is_head = tax_unit.members("is_tax_unit_head", period)
        member_is_spouse = tax_unit.members("is_tax_unit_spouse", period)
        member_is_adult_claimant = member_is_head | member_is_spouse
        member_eligible = tax_unit.members("il_ui_monetarily_eligible", period)
        both_adults_eligible = (
            tax_unit.sum(member_is_adult_claimant & member_eligible) > 1
        )
        minor_dependent = (
            tax_unit.members("age", period) < p.dependents.child_age_limit
        ) & tax_unit.members("is_tax_unit_dependent", period)
        # A child allowance goes to one claimant. Claim weeks identify a sole
        # claimant with payable weeks. Use the tax-unit head to break ties.
        member_weeks = tax_unit.members("weeks_unemployed", period)
        member_earnings = tax_unit.members("il_ui_gross_weekly_earnings", period)
        member_wba = tax_unit.members("il_ui_weekly_benefit_amount", period)
        claiming = (
            member_is_adult_claimant
            & member_eligible
            & (member_weeks > p.duration.waiting_weeks)
            & (member_earnings < member_wba)
        )
        sole_active_claimant = tax_unit.sum(claiming) == 1
        wba = person("il_ui_weekly_benefit_amount", period)
        has_payable_weeks = (
            person("weeks_unemployed", period) > p.duration.waiting_weeks
        ) & (person("il_ui_gross_weekly_earnings", period) < wba)
        child_claimant = is_adult_claimant & (
            ~both_adults_eligible
            | where(sole_active_claimant, has_payable_weeks, is_head)
        )
        has_dependent_child = child_claimant & tax_unit.any(minor_dependent)

        prior_wage = person("il_ui_prior_average_weekly_wage", period).astype(float)
        statewide_wage = p.wba.statewide_average_weekly_wage

        spouse_amount = max_(
            np.ceil(np.round(prior_wage * p.dependents.spouse_rate, 3)),
            p.dependents.spouse_min_amount,
        )
        spouse_maximum = np.ceil(
            np.round(statewide_wage * p.dependents.spouse_combined_max_rate, 5)
        )
        spouse_allowance = clip(spouse_amount, 0, max_(spouse_maximum - wba, 0))

        child_rate = p.dependents.child_rate
        child_minimum = min_(
            p.dependents.child_min_amount_cap,
            np.ceil(wba * p.dependents.child_min_wba_share),
        )
        child_amount = max_(
            np.ceil(np.round(prior_wage * child_rate, 3)),
            child_minimum,
        )
        child_maximum = np.ceil(np.round(statewide_wage * (p.wba.rate + child_rate), 5))
        child_allowance = clip(child_amount, 0, max_(child_maximum - wba, 0))
        return max_(
            where(has_dependent_spouse, spouse_allowance, 0),
            where(has_dependent_child, child_allowance, 0),
        )
