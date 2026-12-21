from policyengine_us.model_api import *

# Arkansas-exempt income sources omitted from ar_gross_income_joint that count
# toward "total income from all sources" for Low Income Tax Table eligibility
# under A.C.A. § 26-51-301(g) and AR1000F Low Income Tax Tables Qualification 1.
# (Note: interest_income already includes tax_exempt_interest_income and
# us_govt_interest_person inside ar_gross_income_joint; military_service_income
# is handled separately below because waiving the active-duty exclusion adds it
# to ar_agi_joint.)
_AR_LOW_INCOME_EXEMPT_SOURCES = (
    "social_security",
    "railroad_benefits",
    "tax_exempt_disability_benefits",
    "workers_compensation",
    "veterans_benefits",
    "child_support_received",
    "financial_assistance",
    "life_insurance_benefits",
    "educational_assistance",
    "tax_exempt_strike_benefits",
    "tax_exempt_pension_income",
    "tax_exempt_retirement_distributions",
    "survivor_benefits",
    "gi_cash_assistance",
    "pfml_benefits",
)

# Income sources in ar_gross_income_joint whose negative values represent
# deductible business/property losses under A.C.A. § 26-51-403(b) rather than
# reductions to § 26-51-404 gross income or § 26-51-301(g) all-source income.
_AR_DEDUCTIBLE_LOSS_SOURCES = (
    "other_net_gain_person",
    "self_employment_income",
    "sstb_self_employment_income",
    "rental_income",
    "partnership_s_corp_income",
    "estate_income",
    "farm_rent_income",
    "farm_operations_income",
)


def _ar_deductible_losses(person, period):
    total = np.zeros(person.count, dtype=np.float32)
    for var_name in _AR_DEDUCTIBLE_LOSS_SOURCES:
        total = total + max_(-person(var_name, period), 0)
    return total


def _ar_joint_effective_status(person, period):
    """Map federal SEPARATE to Arkansas Status 2 (JOINT) for two-spouse units."""
    filing_status = person.tax_unit("filing_status", period)
    statuses = filing_status.possible_values
    has_spouse = person.tax_unit.any(person("is_tax_unit_spouse", period))
    return statuses.encode(
        where(
            has_spouse & (filing_status == statuses.SEPARATE),
            statuses.JOINT,
            filing_status.decode(),
        )
    )


def _ar_round_whole_dollar(amount):
    """Round Arkansas dollar amounts to the nearest whole dollar (half-up).

    AR1000F instructions (p. 12): round 50 cents or more up to the next whole
    dollar; drop 49 cents or less.
    """
    return where(
        amount >= 0,
        np.floor(amount + 0.5 + 1e-6),
        -np.floor(-amount + 0.5 + 1e-6),
    )


def _eval_low_income_table(income_attributed_to_head, filing_status, dependents, p):
    status = filing_status.possible_values
    # AR1000F instructions (p. 12) round to nearest whole dollar (half-up)
    # before reading the Low Income Tax Tables and zero-tax thresholds.
    whole_income = _ar_round_whole_dollar(income_attributed_to_head)
    return select(
        [
            filing_status == status.SINGLE,
            (filing_status == status.HEAD_OF_HOUSEHOLD) & (dependents <= 1),
            (filing_status == status.HEAD_OF_HOUSEHOLD) & (dependents > 1),
            filing_status == status.SEPARATE,
            (filing_status == status.SURVIVING_SPOUSE) & (dependents <= 1),
            (filing_status == status.SURVIVING_SPOUSE) & (dependents > 1),
            (filing_status == status.JOINT) & (dependents <= 1),
            (filing_status == status.JOINT) & (dependents > 1),
        ],
        [
            p.single.calc(whole_income, right=True),
            p.head_of_household.no_or_one_dependent.calc(whole_income, right=True),
            p.head_of_household.two_or_more_dependents.calc(whole_income, right=True),
            # Separate filers are ineligible to use the low income tax tables
            np.inf,
            p.surviving_spouse.no_or_one_dependent.calc(whole_income, right=True),
            p.surviving_spouse.two_or_more_dependents.calc(whole_income, right=True),
            p.joint.no_or_one_dependent.calc(whole_income, right=True),
            p.joint.two_or_more_dependents.calc(whole_income, right=True),
        ],
        default=0,
    )


class ar_low_income_tax_joint(Variable):
    value_type = float
    entity = Person
    label = "Arkansas low income tax when married couples are filing separately"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://www.dfa.arkansas.gov/wp-content/uploads/2022_AR1000F_and_AR1000NR_Instructions.pdf#page=29",
        "https://www.arkleg.state.ar.us/Home/FTPDocument?path=/ACTS/2021R/Public/ACT483.pdf#page=3",
        "https://www.dfa.arkansas.gov/wp-content/uploads/2025_AR1000F_and_AR1000NR_Instructions.pdf#page=12",
        "https://www.dfa.arkansas.gov/wp-content/uploads/TaxTables_FI_2025.pdf#page=3",
        "https://law.justia.com/codes/arkansas/title-26/subtitle-5/chapter-51/subchapter-3/section-26-51-301/",
        "https://law.justia.com/codes/arkansas/title-26/subtitle-5/chapter-51/subchapter-8/section-26-51-815/",
        "https://www.dfa.arkansas.gov/wp-content/uploads/2025_AR1000F_and_AR1000NR_Instructions.pdf#page=14",
        "https://www.dfa.arkansas.gov/wp-content/uploads/2025_AR1000F_and_AR1000NR_Instructions.pdf#page=28",
    )
    defined_for = StateCode.AR

    def formula(person, period, parameters):
        # A spouse's loss can make the joint total negative; the tax base
        # cannot be.
        agi = max_(add(person.tax_unit, period, ["ar_agi_joint"]), 0)
        head = person("is_tax_unit_head", period)
        agi_attributed_to_head = agi * head
        p = parameters(period).gov.states.ar.tax.income.rates.low_income_tax_tables
        filing_status_separate = _ar_joint_effective_status(person, period)
        # Arkansas leaves the table's dependent count undefined in 26-51-301.
        # We use the form's line 7B count to fill that gap: IRC 152 dependents
        # under 26-51-501(a)(3)(B), not unrestricted household members.
        # IRC 152(b)(1) leaves none when either filer can be claimed.
        # The would-be claimant's filing exception (not required to file and
        # filing only for a refund, Publication 501) restores the dependents.
        filer_is_dependent = person.tax_unit(
            "head_or_spouse_is_dependent_elsewhere_without_filing_exception", period
        )
        dependents = where(
            filer_is_dependent, 0, person.tax_unit("tax_unit_dependents", period)
        )
        is_dependent = person("is_tax_unit_dependent", period)
        # A.C.A. § 26-51-301(h) and AR1000F Line 26: a taxpayer claiming a
        # retirement/disability benefits exemption (§ 26-51-307) or an
        # active-duty military compensation exemption (§ 26-51-306) is not
        # eligible to use the Low Income Tax Tables. Include inferred claims
        # from aggregate ar_exemptions overrides as well as calculated amounts.
        p_ret = parameters(
            period
        ).gov.states.ar.tax.income.exemptions.retirement_or_disability_benefits
        claims_retirement_exemption = person.tax_unit.any(
            ~is_dependent
            & (
                (
                    person(
                        "ar_capped_retirement_or_disability_benefits_exemption_person",
                        period,
                    )
                    > 0
                )
                | person(
                    "ar_claims_retirement_or_disability_benefits_exemption_person",
                    period,
                )
                | (
                    p_ret.military_retirement_fully_exempt
                    & person(
                        "ar_claims_military_retirement_exemption_person",
                        period,
                    )
                )
            )
        )
        claims_military_exemption_flag = person(
            "ar_claims_military_service_income_exemption", period
        )
        claims_military_service_exemption = person.tax_unit.any(
            ~is_dependent
            & (person("military_service_income", period) > 0)
            & claims_military_exemption_flag
        )

        # A.C.A. § 26-51-301(g) and § 26-51-815(b): Low Income Tax Table
        # eligibility depends on total income from all sources before
        # exclusions and adjustments, including exempt capital gains, Social
        # Security, railroad retirement, military pay, workers' compensation,
        # veterans benefits, child support, cash gifts, exempt unemployment
        # compensation, and tax-exempt disability/retirement/educational/life-
        # insurance income.
        sim = person.simulation
        raw_cap_gains_unit = person.tax_unit.sum(
            where(
                is_dependent,
                0,
                person("long_term_capital_gains", period)
                + person("short_term_capital_gains", period)
                + max_(person("non_sch_d_capital_gains", period), 0),
            )
        )
        taxable_cap_gains_unit = person.tax_unit.sum(
            where(is_dependent, 0, person("ar_taxable_capital_gains_joint", period))
        )
        # Capital and business/property losses are deducted in computing AGI
        # (§ 26-51-403(b)) rather than reducing § 26-51-301(g) all-source gross
        # income, so floor raw capital gains at zero and add back deductible
        # non-capital losses (Form 4797, Schedule C/E/F).
        exempt_cap_gains_unit = max_(
            max_(raw_cap_gains_unit, 0) - taxable_cap_gains_unit, 0
        )
        other_losses_unit = person.tax_unit.sum(
            where(is_dependent, 0, _ar_deductible_losses(person, period))
        )
        mil_income = person("military_service_income", period)
        mil_ret_exempt = where(
            p_ret.military_retirement_fully_exempt
            & person("ar_claims_military_retirement_exemption_person", period),
            person("ar_military_retirement_income_person", period),
            0,
        )
        exempt_adj = (
            max_(
                person("ar_exemptions", period),
                person("us_govt_interest_person", period)
                + person("ar_other_subtractions", period)
                + mil_ret_exempt,
            )
            if has_input_for_period(sim, "ar_exemptions", period)
            else person("us_govt_interest_person", period)
            + person("ar_other_subtractions", period)
            + mil_ret_exempt
        )
        claimed_mil_adj_unit = person.tax_unit.sum(
            where(
                is_dependent,
                0,
                exempt_adj + where(claims_military_exemption_flag, mil_income, 0),
            )
        )
        agi_supplied = has_input_for_period(sim, "ar_agi_joint", period)
        ti_supplied = has_input_for_period(sim, "ar_taxable_income_joint", period)
        table_agi = agi
        if agi_supplied:
            base_income = agi + exempt_cap_gains_unit + other_losses_unit
            # ar_agi_joint already subtracted ar_other_subtractions,
            # us_govt_interest_person, and military retirement exemptions, and
            # already includes military_service_income whenever the military
            # pay exclusion was waived (~claims_military_exemption_flag).
            income_before_exempt_other = base_income + claimed_mil_adj_unit
        else:
            gross_non_dep = where(
                is_dependent, 0, person("ar_gross_income_joint", period)
            )
            base_income = max_(
                person.tax_unit.sum(gross_non_dep)
                + exempt_cap_gains_unit
                + other_losses_unit,
                0,
            )
            gross_all = base_income + person.tax_unit.sum(
                where(is_dependent, 0, mil_income)
            )
            if ti_supplied:
                ti_unit = max_(
                    person.tax_unit.sum(person("ar_taxable_income_joint", period)), 0
                )
                ded_unit = max_(
                    person.tax_unit.sum(person("ar_deduction_joint", period)), 0
                )
                implied_agi_from_ti = where(ti_unit > 0, ti_unit + ded_unit, 0)
                table_agi = max_(table_agi, implied_agi_from_ti)
                # implied_agi_from_ti reconstructs ar_agi_joint, which already
                # includes any waived active-duty military pay and has already
                # subtracted exemptions, so add only claimed_mil_adj_unit.
                ti_all = where(
                    ti_unit > 0,
                    implied_agi_from_ti
                    + exempt_cap_gains_unit
                    + other_losses_unit
                    + claimed_mil_adj_unit,
                    0,
                )
                income_before_exempt_other = max_(gross_all, ti_all)
            else:
                income_before_exempt_other = gross_all

        exempt_other = add(person, period, _AR_LOW_INCOME_EXEMPT_SOURCES)
        # Employee-paid pretax salary reductions (401k, 403b, HSA, pretax
        # health premiums, and excluded employer-provided dependent-care
        # benefits) reduce Box 1 wages (irs_employment_income) but remain part
        # of total income from all sources under § 26-51-301(g) / Qual. 1.
        ar_taxable_dep_care = person("ar_taxable_dependent_care_benefits", period)
        dep_care_emp = person("dependent_care_employer_benefits", period)
        pretax_dep_care_taxable = min_(ar_taxable_dep_care, dep_care_emp)
        excluded_dep_care = max_(dep_care_emp - ar_taxable_dep_care, 0)
        emp_inc = person("employment_income", period)
        irs_emp_inc = person("irs_employment_income", period)
        known_pretax = max_(
            person("pre_tax_contributions", period) - pretax_dep_care_taxable,
            excluded_dep_care,
        )
        # When Box 1 wages are supplied directly (without employment_income),
        # recover known pretax payroll reductions (401k, 403b, HSA, pretax
        # health premiums, excluded dependent-care benefits).
        irs_emp_supplied = has_input_for_period(sim, "irs_employment_income", period)
        pretax_floor = where(
            irs_emp_supplied | (emp_inc <= 0),
            known_pretax,
            excluded_dep_care,
        )
        excluded_pretax_wages = max_(
            emp_inc - irs_emp_inc - pretax_dep_care_taxable,
            pretax_floor,
        )
        exempt_other = exempt_other + excluded_pretax_wages
        # Add total unemployment compensation when Arkansas excludes it from
        # gross income (through 2017 and in 2020-2021 under Act 154 /
        # § 26-51-404(b)).
        gross_sources = parameters(
            period
        ).gov.states.ar.tax.income.gross_income.sources.joint
        if "total_unemployment_compensation" not in gross_sources:
            exempt_other = exempt_other + person(
                "total_unemployment_compensation", period
            )
        all_source_income = income_before_exempt_other + person.tax_unit.sum(
            where(is_dependent, 0, exempt_other)
        )
        all_source_check = _eval_low_income_table(
            all_source_income * head,
            filing_status_separate,
            dependents,
            p,
        )
        exceeds_all_source_limit = person.tax_unit.any(np.isinf(all_source_check))
        # SSI (monthly calculated benefit, always >= 0) counts toward
        # § 26-51-301(g) all-source income; evaluate it only when at least one
        # otherwise-eligible tax unit is still below the all-source cutoff.
        still_eligible = ~(
            claims_retirement_exemption
            | claims_military_service_exemption
            | exceeds_all_source_limit
        )
        if np.any(still_eligible):
            ssi_unit = person.tax_unit.sum(
                where(is_dependent, 0, max_(person("ssi", period), 0))
            )
            all_source_with_ssi = _eval_low_income_table(
                (all_source_income + ssi_unit) * head,
                filing_status_separate,
                dependents,
                p,
            )
            exceeds_all_source_limit = exceeds_all_source_limit | person.tax_unit.any(
                np.isinf(all_source_with_ssi)
            )

        low_income_tax = _eval_low_income_table(
            table_agi * head, filing_status_separate, dependents, p
        )
        return where(
            claims_retirement_exemption
            | claims_military_service_exemption
            | exceeds_all_source_limit,
            np.inf,
            low_income_tax,
        )
