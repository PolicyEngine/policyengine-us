from policyengine_us.model_api import *


def _pa_business_loss_offset(person, period):
    # PA-40 IN (2025), pp. 15, 17, 20: line 4 nets business profits
    # within one class and one owner (61 Pa. Code § 121.15(d)).
    # Replace only the positive amounts included in federal gross income.
    positive = np.zeros(person.count, dtype=np.float64)
    if period.start.year < 2021:
        return positive
    net = np.zeros_like(positive)
    for source in (
        "self_employment_income",
        "sstb_self_employment_income",
        "farm_operations_income",
        "partnership_s_corp_income",
    ):
        amount = person(source, period)
        positive += max_(0, amount)
        net += amount
    filer = ~person("is_tax_unit_dependent", period)
    return filer * (positive - max_(0, net))


class pa_total_taxable_income(Variable):
    value_type = float
    entity = TaxUnit
    label = "PA total taxable income"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://www.pa.gov/content/dam/copapwp-pagov/en/revenue/documents/formsandpublications/formsforindividuals/pit/documents/2021/2021_pa-40in.pdf#page=8",
        # PDF pages 4, 8, 12: minors file their own PA return even if claimed
        # as a dependent on a federal return (page 4); alimony is not taxable
        # (page 8); contributions to an employer-sponsored retirement plan are
        # PA-taxable compensation (page 12).
        "https://www.pa.gov/content/dam/copapwp-pagov/en/revenue/documents/formsandpublications/formsforindividuals/pit/documents/2025/2025_pa-40in.pdf#page=4",
        # PA PIT Guide, Gross Compensation, "Income Items Always Taxable as
        # Pennsylvania Compensation": "Medicare waiver payments or
        # difficulty of care payments".
        "https://www.pa.gov/agencies/revenue/forms-and-publications/pa-personal-income-tax-guide/gross-compensation#IncomeItemsTaxablePA",
    )
    defined_for = StateCode.PA

    def formula(tax_unit, period, parameters):
        us_gross_income = add(tax_unit, period, ["irs_gross_income"])
        business_offset = tax_unit.sum(
            _pa_business_loss_offset(tax_unit.members, period)
        )
        other_additions = tax_unit("pa_other_additions", period)
        p = parameters(period).gov.states.pa.tax.income
        sources = p.nontaxable_income_sources
        # Federal gross income leaves out dependents' income; dependents file
        # their own PA return, so only the head's and spouse's elective
        # deferrals are added and only their nontaxable amounts subtracted.
        # Pennsylvania taxes Medicaid waiver and difficulty of care payments
        # as compensation, so the pay federal gross income excludes under
        # IRS Notice 2014-7 is added back as well.
        pa_taxable_compensation_additions = tax_unit_non_dep_add(
            tax_unit,
            period,
            ["pa_taxable_elective_deferrals", "excluded_medicaid_waiver_payments"],
        )
        pa_nontaxable_income = tax_unit_non_dep_add(tax_unit, period, sources)
        return max_(
            0,
            us_gross_income
            - business_offset
            + pa_taxable_compensation_additions
            + other_additions
            - pa_nontaxable_income,
        )


class pa_income_from_person_sources(Variable):
    value_type = float
    entity = Person
    label = "Pennsylvania taxable income from individual sources"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.PA
    reference = pa_total_taxable_income.reference

    def formula(person, period, parameters):
        # The existing forgiveness calculation leaves tax-unit items out.
        # The person sources include each employee's own Schedule UE expenses.
        sources = parameters(period).gov.states.pa.tax.income.nontaxable_income_sources
        person_sources = [
            source
            for source in sources
            if person.entity.get_variable(source, check_existence=True).entity.is_person
        ]
        gross_income = person("irs_gross_income", period)
        deferrals = person("pa_taxable_elective_deferrals", period)
        waiver_pay = person("excluded_medicaid_waiver_payments", period)
        nontaxable = add(person, period, person_sources)
        business_offset = _pa_business_loss_offset(person, period)
        return max_(
            0, gross_income - business_offset + deferrals + waiver_pay - nontaxable
        )


class pa_separate_taxable_income(Variable):
    value_type = float
    entity = Person
    label = "Pennsylvania line 9 on a separate return"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.PA
    reference = pa_total_taxable_income.reference

    def formula(person, period, parameters):
        # Person-level nontaxable sources already include each person's
        # Schedule UE expenses and reported US government interest.
        return person("pa_income_from_person_sources", period)


class pa_separate_incomes_available(Variable):
    value_type = bool
    entity = TaxUnit
    label = "Both spouses' Pennsylvania line 9 amounts are known"
    definition_period = YEAR
    defined_for = StateCode.PA
    reference = "https://www.pa.gov/content/dam/copapwp-pagov/en/revenue/documents/formsandpublications/formsforindividuals/pit/documents/2025/2025_pa-40in.pdf#page=21"

    def formula(tax_unit, period, parameters):
        status = tax_unit("filing_status", period)
        joint = status == status.possible_values.JOINT
        if not joint.any():
            return joint
        # A direct input has no owner even if it equals the calculated total.
        if has_input_for_period(tax_unit.simulation, "pa_total_taxable_income", period):
            return np.zeros_like(joint)
        sources = parameters(period).gov.states.pa.tax.income.nontaxable_income_sources
        if "pa_unattributed_us_govt_interest" in sources:
            joint = joint & (tax_unit("pa_unattributed_us_govt_interest", period) == 0)
        additions = tax_unit("pa_other_additions", period)
        total = tax_unit("pa_total_taxable_income", period)
        separate = tax_unit_non_dep_add(
            tax_unit, period, ["pa_separate_taxable_income"]
        )
        # A residual on line 9 cannot be assigned to either spouse.
        return (
            joint
            & (additions == 0)
            & np.isclose(separate, total, rtol=1e-6, atol=0.005)
        )
