from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.medicaid.income.medicaid_irs_gross_income import (
    magi_dependents,
)
from policyengine_us.variables.gov.hhs.medicaid.income.medicaid_magi import (
    filer_social_security_addition_person,
)
from policyengine_us.variables.gov.hhs.tax_unit_fpg import fpg
from policyengine_us.variables.gov.states.md.msde.ccs.md_ccs_countable_income import (
    reported_amount,
)


class il_fpp_income_level(Variable):
    value_type = float
    entity = Person
    label = "Illinois Family Planning Program income level"
    unit = "/1"
    definition_period = YEAR
    reference = (
        "https://www.dhs.state.il.us/page.aspx?item=146077",
        "https://hfs.illinois.gov/medicalclients/familyplanning.html",
        "https://www.ecfr.gov/current/title-42/chapter-IV/subchapter-C/part-435/subpart-G/section-435.603",
        "https://uscode.house.gov/us/usc/t26/s36B/",
        "https://www.irs.gov/pub/irs-drop/n-14-07.pdf",
        # "the person who has the legal right to receive the benefits"
        "https://www.irs.gov/publications/p915",
    )
    documentation = (
        "The applicant's own Medicaid MAGI as a share of the federal poverty "
        "guideline for two people. Calculated income excludes Medicaid waiver "
        "pay excluded from federal gross income under IRS Notice 2014-7. "
        "A married applicant's untaxed Social "
        "Security counts in full and a spouse's doesn't count. An entered "
        "medicaid_magi_person counts as entered. An entered AGI already "
        "contains the taxed part of the applicant's Social Security. If the "
        "applicant reports taxable Social Security, that amount takes priority. "
        "Otherwise a sole filer can report it on the tax return. A joint total "
        "cannot establish each spouse's taxable share. In a 2026 caregiver "
        "example the return raises counted income from $41,000 to $47,500, "
        "ending income eligibility. These figures measure income, not cash "
        "payments. Without a report, unexplained AGI counts as taxed benefits up "
        "to 85% of benefits. For dependents, the model calculates the untaxed "
        "part separately and always applies this estimate. Income "
        "excluded under section 911 is entered for the whole return, so it "
        "counts for a person who files alone and is left out for a couple, "
        "whose entry doesn't say which spouse earned it."
    )
    defined_for = StateCode.IL

    def formula(person, period, parameters):
        # IDHS MR #22.28 and 42 CFR 435.603(k) use the applicant's own
        # Medicaid MAGI, not household income or unmodified AGI.
        magi, has_magi = reported_amount(person, "medicaid_magi_person", period)

        # Replace the filer's share of the return's net benefits with their
        # own untaxed amount, even when the other spouse repaid benefits.
        # The shared filing test already excludes waiver pay for dependents.
        dependent = magi_dependents(person, period)
        waiver_pay = where(
            dependent, 0, person("excluded_medicaid_waiver_payments", period)
        )
        income = magi - waiver_pay
        additions = parameters(period).gov.hhs.medicaid.income.modification
        equal_share = filer_share(person, period, person.filled_array(0.0))
        if "tax_exempt_social_security" in additions:
            # Each person's benefits are their own (IRS Publication 915). A
            # dependent's are already in medicaid_magi_person.
            allocated = filer_social_security_addition_person(person, period, dependent)
            untaxed = max_(
                0,
                person("social_security", period)
                - person("taxable_social_security", period),
            )
            income = income - allocated + where(dependent, 0, untaxed)
        filer = ~person("is_tax_unit_dependent", period)
        filers = person.tax_unit.sum(filer)
        if "section_911_excluded_income" in additions:
            # No entry says which spouse earned the excluded income.
            excluded = person.tax_unit("section_911_excluded_income", period)
            income = income - where(filers > 1, excluded * equal_share, 0)
        # An entered amount is already the person's own and has no such halves.
        income = where(has_magi, magi, income)

        # Core skips the MAGI calculation for everyone if one person enters it.
        # Fill the missing amounts from each person's own income. An entered
        # MAGI takes priority over an entered AGI, even if either is zero.
        agi, has_agi = reported_amount(person, "adjusted_gross_income_person", period)
        use_agi = ~has_magi & (has_agi | has_magi.any())
        if use_agi.any():
            calculated_agi = (
                person("medicaid_adjusted_gross_income_person", period) - waiver_pay
            )
            base = where(has_agi, agi, calculated_agi)
            if "tax_exempt_interest_income" in additions:
                base += person("tax_exempt_interest_income", period)
            if "tax_exempt_social_security" in additions:
                untaxed = where(
                    dependent,
                    person("dependent_tax_exempt_social_security", period),
                    untaxed,
                )
                # Estimate taxed benefits from unexplained AGI only when the
                # filer omitted the taxed part. Dependents use a separate
                # calculation that ignores this entry. At least 15% of benefits
                # remain untaxed under 26 USC 86(a)(2)(B).
                _, has_taxed_benefits = reported_amount(
                    person, "taxable_social_security", period
                )
                tax_unit = person.tax_unit.reference_entity
                taxed, has_taxed = reported_amount(
                    tax_unit, "tax_unit_taxable_social_security", period
                )
                use_return = (
                    has_agi
                    & filer
                    & (filers == 1)
                    & ~has_taxed_benefits
                    & tax_unit.project(has_taxed)
                )
                untaxed = where(
                    use_return,
                    person("social_security", period) - tax_unit.project(taxed),
                    untaxed,
                )
                guesses_taxed_benefits = has_agi & (
                    dependent | ~(has_taxed_benefits | use_return)
                )
                unexplained = where(
                    guesses_taxed_benefits, max_(agi - calculated_agi, 0), 0
                )
                p_taxable = parameters(period).gov.irs.social_security.taxability
                never_taxed = 1 - p_taxable.rate.additional.benefit_cap
                benefits = max_(person("social_security", period), 0)
                base += max_(untaxed - unexplained, never_taxed * benefits)
            if "section_911_excluded_income" in additions:
                base += where(filers == 1, excluded * equal_share, 0)
            income = where(use_agi, np.round(base, 2), income)

        # Fixed household size of 2 per IL FPP policy
        p = parameters(period).gov.states.il.hfs.fpp.eligibility

        # Calculate FPG using fixed household size
        state_group = person.household("state_group_str", period)
        fpp_fpg = fpg(p.household_size, state_group, period, parameters)

        # Return income as fraction of FPL
        return income / fpp_fpg
