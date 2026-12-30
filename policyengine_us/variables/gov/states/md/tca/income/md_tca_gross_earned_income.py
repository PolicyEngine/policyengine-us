from policyengine_us.model_api import *


class md_tca_gross_earned_income(Variable):
    value_type = float
    entity = Person
    label = "Maryland TCA budgeted gross earned income"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.MD
    reference = (
        "https://dsd.maryland.gov/regulations/Pages/07.03.03.13.aspx",
        "https://dsd.maryland.gov/regulations/Pages/07.03.03.07.aspx",
        "https://dhs.maryland.gov/documents/FIA/Manuals/Temporary-Cash-Assistance-Manual/0900-Financial-Eligibility/0902%20TCA%20Earned%20Income%20rev%2011.22.doc",
    )

    # Start with the November 2022 manual revision. Earlier years weren't checked.
    def formula_2022_11(person, period, parameters):
        year = period.this_year
        p = parameters(period).gov.states.md.tca.income
        student_child = (
            person("is_in_secondary_school", year)
            & person("is_full_time_student", year)
            & (person("age", year) < p.child_student_age_limit)
        )
        # Expected graduation during the year the student turns 19 is unknown.
        parent = person("is_tax_unit_head_or_spouse", year)
        child = (person("is_child", year) | student_child) & ~parent
        excluded = (
            child
            | (person("ssi", period) > 0)
            | person("md_tca_excluded_adult_child", period)
        )
        monthly = person("tanf_gross_earned_income", period)
        # Use the annual method for all pay. This approximates the monthly
        # divisor of 4.3. Restore cents lost to float32 before dropping them.
        return where(excluded, 0, budget_earnings(monthly * MONTHS_IN_YEAR, p))


def budget_earnings(annual, p):
    whole_dollars = np.trunc(np.round(annual.astype(np.float64), 2))
    weekly = np.trunc(whole_dollars / WEEKS_IN_YEAR)
    return weekly * p.budget_weeks_per_month
