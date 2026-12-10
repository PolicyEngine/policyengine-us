from policyengine_us.model_api import *


class ok_tanf_dependent_care_deduction(Variable):
    value_type = float
    entity = SPMUnit
    label = "Oklahoma TANF dependent care deduction"
    unit = USD
    definition_period = MONTH
    documentation = (
        "Child care for excluded assistance unit members is not deductible. "
        "With only unit-level net expenses, the model uses the share of "
        "pre-subsidy expenses attributed to included members; without any "
        "such attribution, it uses the aggregate net expense."
    )
    reference = (
        # PDF pages 565-566
        "https://oklahoma.gov/content/dam/ok/en/omma/content/rulemaking-process/rules/Register_Volume-42_Issue-20.pdf#page=565",
        "https://oklahoma.gov/content/dam/ok/en/okdhs/documents/okdhs-pdf-library/policy/proposed-policy/2025-perms/25-10%20circ.pdf#page=45",
    )
    defined_for = StateCode.OK

    def formula(spm_unit, period, parameters):
        # Per OAC 340:10-3-33(b)(3): Dependent care expenses may be deducted
        # up to $200/month for dependents under age 2
        # up to $175/month for dependents age 2 and older or for an
        # incapacitated adult included in the TANF assistance unit
        p = parameters(period).gov.states.ok.dhs.tanf.income
        person = spm_unit.members
        member = person("ok_tanf_is_assistance_unit_member", period)

        # Get dependent status and age in years
        dependent = person("is_tax_unit_dependent", period)
        incapacitated_adult = person("is_adult", period.this_year) & person(
            "is_incapable_of_self_care", period.this_year
        )
        age = person("monthly_age", period)  # Returns true age in years

        # Calculate maximum deduction per care recipient based on age
        care_recipient = member & (dependent | incapacitated_adult)
        max_deduction_per_person = p.deductions.dependent_care.calc(age)
        total_max_deduction = spm_unit.sum(max_deduction_per_person * care_recipient)

        # Cap at actual care expenses.
        childcare_expenses = spm_unit("childcare_expenses", period)
        # OAC 340:10-3-57(h)(1) prohibits diverting income to nonmembers.
        person_childcare_expenses = person("pre_subsidy_childcare_expenses", period)
        total_childcare_expenses = spm_unit.sum(person_childcare_expenses)
        included_childcare_expenses = spm_unit.sum(person_childcare_expenses * member)
        # Subsidies are modeled at the SPM-unit level. Apportion net expenses
        # using pre-subsidy shares, retaining unattributed aggregate inputs.
        included_share = np.divide(
            included_childcare_expenses,
            total_childcare_expenses,
            out=np.ones_like(total_childcare_expenses),
            where=total_childcare_expenses > 0,
        )
        childcare_expenses = childcare_expenses * included_share
        adult_care_expenses = spm_unit.sum(
            person("care_expenses", period) * member * incapacitated_adult
        )

        return min_(childcare_expenses + adult_care_expenses, total_max_deduction)
