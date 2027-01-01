from policyengine_us.model_api import *


class ut_medicaid_ltss_cost_of_care_contribution(Variable):
    value_type = float
    entity = Person
    label = (
        "Utah Medicaid nursing home resident's monthly contribution to the cost of care"
    )
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.UT
    documentation = (
        "Amount the resident must pay the nursing home each month from their "
        "own income after deductions. Only the resident's income counts. "
        "Enter health insurance premiums and uncovered medical bills the "
        "resident pays in medicaid_ltss_medically_needy_expenses for each "
        "month separately. The amount is $0 for anyone outside the Utah screen."
    )
    reference = (
        "https://www.law.cornell.edu/regulations/utah/Utah-Admin-Code-R414-304-11",
        "https://medicaid-documents.dhhs.utah.gov/Documents/pdfs/Medicaid_nursing_home_information.pdf#page=6",
        "https://oepmanuals.dhhs.utah.gov/400_Income_and_Household_Requirments/463-1_Institutional_Medicaid_-_Determining_the_Contribution_To_Care.htm",
    )

    def formula_2026_01_01(person, period, parameters):
        p = parameters(period).gov.hhs.medicaid.eligibility.long_term_care.financial.ut

        def cents(name):
            return np.round(np.asarray(person(name, period), dtype=np.float64), 2)

        pathway = person("medicaid_ltss_financial_pathway", period)
        covered = pathway == pathway.possible_values.INSTITUTIONAL_MEDICALLY_NEEDY
        earned = np.maximum(
            cents("medicaid_ltss_gross_earned_income") - p.earned_income_deduction, 0
        )
        unearned = np.maximum(
            cents("medicaid_ltss_gross_unearned_income")
            - cents("medicaid_ltss_ssi_income")
            - cents("medicaid_ltss_excluded_non_income"),
            0,
        )
        expenses = where(
            person("medicaid_ltss_medically_needy_expenses_explicit_marker", period),
            np.maximum(cents("medicaid_ltss_medically_needy_expenses"), 0),
            0,
        )
        contribution = np.maximum(
            earned + unearned - p.personal_needs_allowance - expenses, 0
        )
        return where(covered, np.round(contribution, 2), 0)
