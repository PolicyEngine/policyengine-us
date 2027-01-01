from policyengine_us.model_api import *
from policyengine_us.variables.gov.ed.pell_grant._tax_year import (
    in_whole_dollars,
    worksheet_step,
)


class pell_grant_head_contribution(Variable):
    value_type = float
    entity = Person
    unit = USD
    label = "Pell Grant head contribution"
    definition_period = YEAR
    reference = (
        "https://uscode.house.gov/us/usc/t20/s1087oo/#e",
        "https://uscode.house.gov/us/usc/t20/s1087qq/#d",
        "https://fsapartners.ed.gov/sites/default/files/2024-01/20242025FAFSAPellEligibilityandSAIGuide.pdf#page=18",
        # PDF pages 7, 9
        "https://fsapartners.ed.gov/sites/default/files/2021-08/2223EFCFormulaGuide.pdf#page=7",
        # Number in college: 1087oo(b)(3), 1087pp(a)(2) and 1087qq(a)(3).
        "https://www.govinfo.gov/content/pkg/USCODE-2018-title20/html/USCODE-2018-title20-chap28-subchapIV-partF-sec1087oo.htm",
        "https://www.govinfo.gov/content/pkg/USCODE-2018-title20/html/USCODE-2018-title20-chap28-subchapIV-partF-sec1087pp.htm",
        "https://www.govinfo.gov/content/pkg/USCODE-2018-title20/html/USCODE-2018-title20-chap28-subchapIV-partF-sec1087qq.htm",
    )

    def formula(person, period, parameters):
        adjusted_available_income = person(
            "pell_grant_head_adjusted_available_income", period
        )
        formula = person("pell_grant_formula", period)
        p = parameters(period).gov.ed.pell_grant
        if not p.uses_sai:
            # The EFC worksheet applies the rates to a whole-dollar amount.
            adjusted_available_income = np.floor(adjusted_available_income + 0.5)
        positive_head_contribution = p.head.marginal_rate.calc(
            adjusted_available_income
        )
        if p.uses_sai:
            # Use the SAI guide's table for whole-dollar worksheets.
            positive_head_contribution = where(
                in_whole_dollars(person, period),
                p.sai.contribution_rate.calc(adjusted_available_income),
                positive_head_contribution,
            )
        negative_head_contribution = max_(
            adjusted_available_income * p.head.negative_rate,
            p.head.min_contribution,
        )
        total_head_contribution = where(
            adjusted_available_income >= 0,
            positive_head_contribution,
            negative_head_contribution,
        )
        total = where(
            formula == formula.possible_values.B,
            adjusted_available_income,
            total_head_contribution,
        )

        if p.uses_sai:
            return worksheet_step(person, period, total)
        else:
            # EFC line 26 rounds the total before dividing by the number
            # in college. The EFC formula rounds each student's share.
            # Whole dollars times whole percents give whole cents. Restore
            # them so that a floating-point 0.49999 still rounds up.
            total = np.floor(np.round(total, 2) + 0.5)
            dependents = person.tax_unit("pell_grant_dependents_in_college", period)
            # A joint return already counts both spouses' dependents. Only
            # combine separate returns for the independent student's divisor.
            filer = person("is_tax_unit_head_or_spouse", period)
            separate = filer & (person.tax_unit.sum(filer) == 1)
            dependents = where(
                separate,
                person.marital_unit.sum(separate * dependents),
                dependents,
            )
            # Formula A leaves the parents out of the number in college (20
            # U.S.C. 1087oo(b)(3)). Formula B counts the student and a spouse
            # in college (1087pp(a)(2)). Formula C also counts the dependents
            # in college (1087qq(a)(3)). B and C count the student being
            # assessed even without the college input.
            in_college = person("is_full_time_college_student", period) | person(
                "is_part_time_college_student", period
            )
            filing_student = person("is_tax_unit_head_or_spouse", period) & in_college
            # Joint filers can also share a marital unit. Count a spouse once.
            spouse = (person.tax_unit.sum(filing_student) > filing_student) | (
                person.marital_unit.sum(in_college) > in_college
            )
            number_in_college = select(
                [
                    formula == formula.possible_values.A,
                    formula == formula.possible_values.B,
                ],
                [max_(dependents, 1), 1 + spouse],
                default=1 + spouse + dependents,
            )
            return total / number_in_college
