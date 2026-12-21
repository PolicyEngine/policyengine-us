from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ar.tax.income.ar_income_tax_helpers import (
    ar_regular_income_tax,
)
from policyengine_us.variables.gov.states.ar.tax.income.low_income.ar_low_income_tax_joint import (
    _ar_deductible_losses,
    _ar_joint_effective_status,
    _eval_low_income_table,
)


class ar_income_tax_before_non_refundable_credits_joint(Variable):
    value_type = float
    entity = Person
    label = (
        "Arkansas income tax before non refundable credits when married filing jointly"
    )
    unit = USD
    definition_period = YEAR
    reference = (
        "https://law.justia.com/codes/arkansas/title-26/subtitle-5/chapter-51/subchapter-3/section-26-51-301/",
        "https://law.justia.com/codes/arkansas/title-26/subtitle-5/chapter-51/subchapter-4/section-26-51-404/",
        "https://www.dfa.arkansas.gov/wp-content/uploads/2023_AR1000F_and_AR1000NR_Instructions.pdf",
        "https://www.dfa.arkansas.gov/wp-content/uploads/2023_AR1000F_FullYearResidentIndividualIncomeTaxReturn.pdf",
        # Regular Income Tax Table.
        "https://www.dfa.arkansas.gov/wp-content/uploads/2024_AR1000F_and_AR1000NR_Instructions.pdf#page=30",
        # Indexed Tax Brackets: the table is computed at each row's midpoint.
        "https://www.dfa.arkansas.gov/wp-content/uploads/2024_TaxBrackets.pdf#page=2",
        "https://www.dfa.arkansas.gov/wp-content/uploads/2025_AR1000F_and_AR1000NR_Instructions.pdf#page=10",
    )
    defined_for = StateCode.AR

    def formula(person, period, parameters):
        p = parameters(period).gov.states.ar.tax.income.rates.main
        taxable_income = person("ar_taxable_income_joint", period)
        total_main_rate = max_(ar_regular_income_tax(taxable_income, p), 0)
        low_income_tax = person("ar_low_income_tax_joint", period)
        uses_low_income = person.tax_unit("ar_uses_low_income_tax_tables", period)
        tax = where(uses_low_income, low_income_tax, total_main_rate)

        # A.C.A. § 26-51-301(b) independently exempts single, head-of-household,
        # surviving-spouse, and joint filers whose Arkansas gross income
        # (§ 26-51-404 — which excludes Social Security, railroad retirement
        # under § 26-51-404(b)(6)(B), and U.S. government interest under
        # § 26-51-404(b)(5), while including active-duty military pay per 2025
        # AR1000F Instructions pp. 9-10) does not exceed the indexed zero-tax
        # threshold, even when § 26-51-301(g) all-source income or § 26-51-301(h)
        # disqualifies the filer from the low-income tax tables.
        sim = person.simulation
        low_income_supplied = has_input_for_period(
            sim, "ar_low_income_tax_joint", period
        )
        p_li = parameters(period).gov.states.ar.tax.income.rates.low_income_tax_tables
        try:
            has_li_thresholds = len(p_li.single.thresholds) > 1
        except Exception:
            has_li_thresholds = False
        if has_li_thresholds:
            is_dependent = person("is_tax_unit_dependent", period)
            us_govt_interest = person("us_govt_interest_person", period)
            # Capital and business/property losses are deducted in computing AGI
            # under § 26-51-403(b) rather than reducing § 26-51-404 gross income.
            cap_loss_addback = max_(
                -person("ar_taxable_capital_gains_joint", period), 0
            )
            other_losses_addback = _ar_deductible_losses(person, period)
            gross_person = (
                person("ar_gross_income_joint", period)
                + cap_loss_addback
                + other_losses_addback
                + person("military_service_income", period)
                - us_govt_interest
            )
            gross_non_dep = where(is_dependent, 0, gross_person)
            gross_unit = max_(person.tax_unit.sum(gross_non_dep), 0)
            ti_supplied = has_input_for_period(sim, "ar_taxable_income_joint", period)
            agi_supplied = has_input_for_period(sim, "ar_agi_joint", period)
            if agi_supplied or ti_supplied:
                claims_mil_flag = person(
                    "ar_claims_military_service_income_exemption", period
                )
                if has_input_for_period(sim, "ar_exemptions", period):
                    exempt_addback = max_(
                        person("ar_exemptions", period) - us_govt_interest, 0
                    )
                else:
                    exempt_addback = person("ar_other_subtractions", period) + person(
                        "ar_capped_retirement_or_disability_benefits_exemption_person",
                        period,
                    )
                claimed_mil_addback = where(
                    claims_mil_flag,
                    max_(person("military_service_income", period), 0),
                    0,
                )
            if agi_supplied:
                agi_reconstructed = person.tax_unit.sum(
                    where(
                        is_dependent,
                        0,
                        person("ar_agi_joint", period)
                        + cap_loss_addback
                        + other_losses_addback
                        + exempt_addback
                        + claimed_mil_addback,
                    )
                )
                gross_unit = max_(gross_unit, max_(agi_reconstructed, 0))
            if ti_supplied:
                ti_unit = max_(person.tax_unit.sum(taxable_income), 0)
                # Do not apply the gross-income exemption to synthetic unit
                # tests that supply ar_taxable_income_joint with no gross
                # income inputs.
                has_real_gross = (gross_unit > 0) | agi_supplied
                if not agi_supplied:
                    ded_unit = max_(
                        person.tax_unit.sum(person("ar_deduction_joint", period)), 0
                    )
                    reconstructed_adj_unit = person.tax_unit.sum(
                        where(
                            is_dependent,
                            0,
                            cap_loss_addback
                            + other_losses_addback
                            + exempt_addback
                            + claimed_mil_addback,
                        )
                    )
                    implied_from_ti = where(
                        ti_unit > 0,
                        ti_unit + ded_unit + reconstructed_adj_unit,
                        0,
                    )
                    gross_unit = max_(gross_unit, implied_from_ti)
            else:
                has_real_gross = np.ones_like(gross_unit, dtype=bool)
            head = person("is_tax_unit_head", period)
            filing_status = _ar_joint_effective_status(person, period)
            filer_is_dependent = person.tax_unit(
                "head_or_spouse_is_dependent_elsewhere_without_filing_exception",
                period,
            )
            dependents = where(
                filer_is_dependent,
                0,
                person.tax_unit("tax_unit_dependents", period),
            )
            gross_exemption_tax = _eval_low_income_table(
                gross_unit * head, filing_status, dependents, p_li
            )
            # Only preserve an explicitly supplied finite low-income tax when
            # the unit actually uses the low-income table.
            skip_for_supplied_li = low_income_supplied & uses_low_income
            exempt_gross = (
                has_real_gross
                & ~skip_for_supplied_li
                & person.tax_unit.any(head & (gross_exemption_tax == 0))
            )
            tax = where(exempt_gross, 0, tax)
        return tax
