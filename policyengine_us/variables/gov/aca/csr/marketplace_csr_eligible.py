from policyengine_us.model_api import *
from policyengine_us.variables.gov.aca.csr._income import csr_income


class marketplace_csr_eligible(Variable):
    value_type = bool
    entity = TaxUnit
    label = "Tax unit is eligible for ordinary Marketplace cost-sharing reductions"
    definition_period = YEAR
    reference = "https://www.ecfr.gov/current/title-45/section-155.305#p-155.305(g)"
    documentation = (
        "The model prices one Marketplace policy per tax unit. Under 45 CFR "
        "155.305(g)(3), a policy covering people who would be eligible for "
        "different cost-sharing reductions gets only the category all of "
        "them qualify for, so a policy that also covers an enrollee without "
        "premium tax credit eligibility (one outside the tax family, such as "
        "a spouse who can be claimed on another return) gets none."
    )

    def formula_2014(tax_unit, period, parameters):
        person = tax_unit.members
        receives_aca = tax_unit.sum(person("person_receives_aca", period)) > 0
        enrollee = person("is_aca_marketplace_enrollee", period)
        # The rating cap can leave an insured child with no marginal
        # premium. Check that enrollee's substantive conditions as though
        # separately insured, as required by 45 CFR 155.305(g)(3).
        # Preserve supplied PTC eligibility for those who do pay a premium.
        ptc_eligible = where(
            person("pays_aca_premium", period),
            person("is_aca_ptc_eligible", period),
            person("is_aca_ptc_eligible_before_premium", period),
        )
        every_enrollee_eligible = ~tax_unit.any(enrollee & ~ptc_eligible)
        category = tax_unit("selected_marketplace_plan_category", period)
        silver_selected = category == category.possible_values.SILVER
        magi = csr_income(tax_unit, period)
        guideline = tax_unit("aca_fpg", period).astype(np.float64)
        # Zero represents an undefined guideline. Compare against the
        # inclusive dollar ceiling in float64 to avoid rounding onto it.
        maximum = parameters(period).gov.aca.csr.income_threshold.maximum
        # 45 CFR 155.305(g)(2)(i), (4). A supplied PTC worksheet
        # fraction can pass the upstream gates even below poverty.
        meets_floor = (magi >= guideline) | tax_unit(
            "aca_ptc_below_fpl_immigration_exception", period
        )
        income_eligible = (guideline > 0) & meets_floor & (magi <= guideline * maximum)
        return (
            receives_aca & every_enrollee_eligible & silver_selected & income_eligible
        )
