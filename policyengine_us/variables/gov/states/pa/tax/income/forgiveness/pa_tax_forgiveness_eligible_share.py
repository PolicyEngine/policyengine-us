from policyengine_us.model_api import YEAR, StateCode, TaxUnit, Variable, max_, where


class pa_tax_forgiveness_eligible_share(Variable):
    value_type = float
    entity = TaxUnit
    label = "Share of Pennsylvania tax on which tax forgiveness can be claimed"
    documentation = (
        "The share of the return's Pennsylvania income tax that belongs to a "
        "head or spouse who can claim Tax Forgiveness. It is one unless a "
        "filer can be claimed as a dependent on another return. When one "
        "spouse can be claimed, the spouses must file separate Pennsylvania "
        "returns and each spouse's Tax Forgiveness is determined separately, "
        "so it applies only to the tax on the eligible spouse's own income. "
        "Use each spouse's share of income after deductions when the "
        "individual amounts reconcile with line 11. Otherwise use the "
        "share before deductions, leaving out tax-unit sources."
    )
    unit = "/1"
    definition_period = YEAR
    defined_for = StateCode.PA
    reference = (
        # 2025 PA-40 Schedule SP instructions, Section I: "When one spouse is
        # claimed as a dependent on another person's federal income tax
        # return, otherwise qualifying married taxpayers must file separately."
        "https://www.pa.gov/content/dam/copapwp-pagov/en/revenue/documents/formsandpublications/formsforindividuals/pit/documents/2025/2025_pa-40sp.pdf#page=5",
        # "Each spouse's tax forgiveness, if any, must be determined separately."
        "https://www.pa.gov/agencies/revenue/forms-and-publications/pa-personal-income-tax-guide/tax-forgiveness",
        # Medicaid waiver payments are always taxable as PA compensation.
        "https://www.pa.gov/agencies/revenue/forms-and-publications/pa-personal-income-tax-guide/gross-compensation#IncomeItemsTaxablePA",
    )

    def formula(tax_unit, period, parameters):
        person = tax_unit.members
        filer = person("is_tax_unit_head_or_spouse", period)
        eligible = person("pa_tax_forgiveness_eligible", period)
        # Schedule SP combines eligibility income but uses each spouse's
        # own tax, proportional to PA-40 line 11. Allow $1 for float32
        # rounding when comparing the individual amounts to the return.
        adjusted = person("pa_adjusted_taxable_income_indiv", period) * filer
        line_11 = tax_unit("pa_adjusted_taxable_income", period)
        reconciles = abs(tax_unit.sum(adjusted) - line_11) <= 1
        # Otherwise keep main's split before deductions. It includes
        # elective deferrals and excluded Medicaid waiver pay, and takes
        # out only the exclusions recorded at the person level.
        before = person("pa_income_before_tax_unit_exclusions", period)
        # A spouse's separate tax is never below zero, even when their
        # deductions exceed their own income.
        own = max_(0, where(tax_unit.project(reconciles), adjusted, before)) * filer
        total = tax_unit.sum(own)
        eligible_income = tax_unit.sum(own * eligible)
        # With no taxable income there is no tax; split evenly.
        eligible_count = tax_unit.sum(filer & eligible)
        filer_count = max_(tax_unit.sum(filer), 1)
        share = where(
            total > 0,
            eligible_income / where(total > 0, total, 1),
            eligible_count / filer_count,
        )
        # Section 301(c.2) excludes any filer who can be claimed elsewhere.
        claimable = person("claimable_as_dependent_on_another_return", period)
        filer_is_claimable = tax_unit.any(filer & claimable)
        return where(filer_is_claimable, share, 1)
