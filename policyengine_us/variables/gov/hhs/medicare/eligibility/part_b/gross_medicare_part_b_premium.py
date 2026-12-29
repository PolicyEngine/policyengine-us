from policyengine_us.model_api import *


class gross_medicare_part_b_premium(Variable):
    value_type = float
    entity = Person
    label = "Gross Medicare Part B premium"
    unit = USD
    definition_period = YEAR
    defined_for = "is_medicare_eligible"
    reference = (
        "https://www.medicare.gov/basics/costs/medicare-costs#partB",
        "https://www.law.cornell.edu/uscode/text/42/1395q#a_2_A",
        "https://www.law.cornell.edu/uscode/text/42/1395r#a_2",
    )
    documentation = "Annual Medicare Part B premium before Medicare Savings Program coverage, including any income-related monthly adjustment amount. Based on modified adjusted gross income from 2 years prior, or from the benefit year when gov.simulation.medicare_irmaa_uses_current_year_income is true (medicare_irmaa_magi)."

    def formula(person, period, parameters):
        tax_unit = person.tax_unit
        filing_status_holder = tax_unit.simulation.get_holder("filing_status")
        filing_status = tax_unit("filing_status", period)
        status = filing_status_holder.variable.possible_values
        is_separate_filer = filing_status == status.SEPARATE
        # 42 U.S.C. § 1395r(i)(3)(C)(iii): use the individual schedule for
        # separate filers who lived apart throughout the IRMAA tax year.
        lived_apart = tax_unit("medicare_irmaa_lived_apart_all_tax_year", period)
        uses_single_scale = (filing_status == status.SINGLE) | (
            is_separate_filer & lived_apart
        )
        uses_separate_scale = is_separate_filer & ~lived_apart
        is_joint = filing_status == status.JOINT
        is_head_of_household = filing_status == status.HEAD_OF_HOUSEHOLD
        is_surviving_spouse = filing_status == status.SURVIVING_SPOUSE
        magi = tax_unit("medicare_irmaa_magi", period)
        base = person("base_part_b_premium", period)

        p = parameters(period).gov.hhs.medicare.part_b.irmaa

        irmaa_amount = select(
            [
                uses_single_scale,
                is_joint,
                is_head_of_household,
                is_surviving_spouse,
                uses_separate_scale,
            ],
            [
                p.single.calc(magi),
                p.joint.calc(magi),
                p.head_of_household.calc(magi),
                p.surviving_spouse.calc(magi),
                p.separate.calc(magi),
            ],
        )

        # Part B cannot begin before disability entitlement. Keep the base
        # annual rate intact for programs that calculate one month's payment.
        covered_months = MONTHS_IN_YEAR - sum(
            person("is_before_medicare_disability_entitlement", month)
            for month in period.get_subperiods(MONTH)
        )
        return (base / MONTHS_IN_YEAR + irmaa_amount) * covered_months
