from policyengine_us.model_api import *
from policyengine_us.variables.household.expense.childcare.pre_subsidy_childcare_expenses import (
    get_minors_childcare_charge,
)
from policyengine_us.variables.gov.states.vt.dcf.ccfap.vt_ccfap_child_bill import (
    itemizes_childcare_charges,
)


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
        "applies in either case. From June 2013, enter pre_subsidy_childcare_expenses "
        "on each dependent receiving care to apply each person's own limit."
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
        childcare_expenses = spm_unit("childcare_expenses", period)
        # OAC 340:10-3-57(h)(1) prohibits diverting income to nonmembers.
        person_childcare_expenses = get_minors_childcare_charge(person, period)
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

        # OAC 340:10-3-33(3)(B), amended June 1, 2013.
        if (period.start.year, period.start.month) < (2013, 6):
            return min_(childcare_expenses + adult_care_expenses, total_max_deduction)

        return care_deduction_by_person(
            spm_unit,
            period,
            member,
            dependent,
            incapacitated_adult,
            max_deduction_per_person,
            childcare_expenses,
            person_childcare_expenses,
            included_childcare_expenses,
        )


def care_deduction_by_person(
    spm_unit,
    period,
    member,
    dependent,
    incapacitated_adult,
    limit,
    included_net,
    charge,
    included_charges,
):
    person = spm_unit.members
    adult = min_(person("care_expenses", period), limit) * member * incapacitated_adult
    # A dependent who also receives adult care has one limit for both.
    remaining = (limit - adult) * member * dependent
    itemized = itemizes_childcare_charges(spm_unit, period.this_year) & ~spm_unit.any(
        (charge > 0) & ~dependent
    )
    # The net bill already excludes nonmembers, so use the same group
    # in the denominator to avoid excluding their share twice.
    net_fraction = np.divide(
        included_net,
        included_charges,
        out=np.zeros_like(included_net),
        where=included_charges > 0,
    )
    individual = spm_unit.sum(min_(charge * spm_unit.project(net_fraction), remaining))
    pooled = min_(included_net, spm_unit.sum(remaining))
    return spm_unit.sum(adult) + where(itemized, individual, pooled)
