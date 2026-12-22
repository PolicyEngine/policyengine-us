from policyengine_us.model_api import *


class ok_tanf_dependent_care_deduction(Variable):
    value_type = float
    entity = SPMUnit
    label = "Oklahoma TANF dependent care deduction"
    unit = USD
    definition_period = MONTH
    documentation = (
        "The deduction uses the included members' share of net child care "
        "expenses, based on reported person-level pre-subsidy costs or the "
        "upstream equal split of unit-level pre-subsidy costs among children. "
        "If modeled person-level pre-subsidy costs have no positive total, "
        "the deduction uses the unit's net expense. The included-member cap "
        "applies in either case."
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
        age = person("age_in_month", period)  # Returns true age in years

        # Calculate maximum deduction per care recipient based on age
        care_recipient = member & (dependent | incapacitated_adult)
        max_deduction_per_person = p.deductions.dependent_care.calc(age)
        total_max_deduction = spm_unit.sum(max_deduction_per_person * care_recipient)

        # Cap at actual care expenses.
        # Count the bill only for a dependent child or an incapacitated person.
        childcare_expenses = spm_unit("childcare_expenses", period) * spm_unit(
            "cash_assistance_share_of_childcare_bill", period.this_year
        )
        # OAC 340:10-3-57(h)(1) prohibits diverting income to nonmembers.
        person_childcare_expenses = person("pre_subsidy_childcare_expenses", period)
        total_childcare_expenses = spm_unit.sum(person_childcare_expenses)
        included_childcare_expenses = spm_unit.sum(person_childcare_expenses * member)
        # Apportion unit-level net expenses by reported or imputed shares.
        # Use the full net expense when pre-subsidy costs have no positive total.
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
