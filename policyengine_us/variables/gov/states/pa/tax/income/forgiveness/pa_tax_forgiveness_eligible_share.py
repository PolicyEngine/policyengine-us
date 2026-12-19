from policyengine_us.model_api import (
    StateCode,
    TaxUnit,
    Variable,
    YEAR,
    add,
    max_,
    where,
)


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
        "Each spouse's tax is approximated by that spouse's share of the "
        "spouses' Pennsylvania taxable income, leaving out tax-unit amounts "
        "that cannot be traced to either spouse."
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
        # Each filer's own Pennsylvania taxable income: federal gross income
        # plus the elective deferrals and the excluded Medicaid waiver pay
        # Pennsylvania taxes, less the person-level amounts Pennsylvania does
        # not tax.
        sources = parameters(period).gov.states.pa.tax.income.nontaxable_income_sources
        person_sources = [
            source
            for source in sources
            if tax_unit.entity.get_variable(
                source, check_existence=True
            ).entity.is_person
        ]
        nontaxable = add(person, period, person_sources)
        # The person sources already include each spouse's reported Treasury
        # interest. Condition on the unattributed amount excluded on line 9 so
        # each spouse's weight removes any extra Treasury interest that must be
        # theirs within the filers' remaining room.
        if "pa_unattributed_us_govt_interest" in sources:
            unattributed = tax_unit("pa_unattributed_us_govt_interest", period)
            reported = person("us_govt_interest_person", period)
            room = max_(0, person("taxable_interest_income", period) - reported)
            non_dependent = ~person("is_tax_unit_dependent", period)
            filer_room = tax_unit.sum(room * non_dependent)
            filer_non_treasury = max_(0, filer_room - unattributed)
            inferred = max_(
                0, room * non_dependent - tax_unit.project(filer_non_treasury)
            )
            nontaxable = nontaxable + inferred.astype(nontaxable.dtype)
        gross_income = person("irs_gross_income", period)
        taxable_deferrals = person("pa_taxable_elective_deferrals", period)
        waiver_pay = person("excluded_medicaid_waiver_payments", period)
        own = (
            max_(0, gross_income + taxable_deferrals + waiver_pay - nontaxable) * filer
        )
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
