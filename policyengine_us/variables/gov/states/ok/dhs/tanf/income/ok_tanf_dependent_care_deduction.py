from policyengine_us.model_api import *
from policyengine_us.tools.general import has_input_for_period
from policyengine_us.tools.social_security_inputs import holds_dataset_inputs
from policyengine_us.variables.gov.states.vt.dcf.ccfap.vt_ccfap_child_bill import (
    reports_childcare_charge,
)
from policyengine_us.variables.household.expense.childcare.childcare_expenses import (
    reported_childcare_expenses,
)
from policyengine_us.variables.gov.states.ok.dhs.tanf.income.ok_tanf_countable_earned_income import (
    ordinary_countable_earned_income,
    program_pay,
)
from policyengine_us.variables.household.expense.childcare.pre_subsidy_childcare_expenses import (
    get_minors_childcare_charge,
)


def _childcare_costs(spm_unit, year):
    """Annual net expense and individual charges before apportionment."""
    person = spm_unit.members
    simulation = spm_unit.simulation
    net = spm_unit("childcare_expenses", year)
    supplied = has_input_for_period(simulation, "childcare_expenses", year)
    missing_net = np.signbit(net) if supplied else spm_unit.filled_array(False)
    charges = get_minors_childcare_charge(person, year)
    if year.start.year >= 2024 and holds_dataset_inputs(simulation):
        # Survey bills already reflect subsidies.
        if missing_net.any():
            paid = max_(reported_childcare_expenses(spm_unit, year), 0)
            net = where(missing_net, paid * spm_unit.any(person("is_child", year)), net)
        return net, charges

    restore = spm_unit.filled_array(False)
    if has_input_for_period(simulation, "pre_subsidy_childcare_expenses", year):
        # A reported zero is an itemized charge. Restore the ordinary split
        # only in units with no itemized charges of their own.
        bill = spm_unit("spm_unit_pre_subsidy_childcare_expenses", year)
        restore = (bill > 0) & ~spm_unit.any(reports_childcare_charge(person, year))
        shares = person("shares_childcare_bill", year)
        share = bill / max_(spm_unit.sum(shares), 1)
        minor = shares & person("is_child", year)
        charges = where(
            spm_unit.project(restore), spm_unit.project(share) * minor, charges
        )
    # A suppressed split also suppresses the calculated net expense.
    restore_net = missing_net if supplied else restore
    if restore_net.any():
        paid = spm_unit("child_care_subsidies", year)
        absorbed = spm_unit("regular_child_care_charges_providers_absorb", year)
        net = where(restore_net, max_(spm_unit.sum(charges) - paid - absorbed, 0), net)
    return net, charges


def pay_eligible_for_care(spm_unit, period, earned):
    # OAC 340:10-3-33(3)(A) excludes program wages from the care deduction.
    return max_(earned - program_pay(spm_unit, period), 0)


def earnings_after_care(spm_unit, period, earned):
    care = spm_unit("ok_tanf_dependent_care_deduction", period)
    return earned - min_(care, pay_eligible_for_care(spm_unit, period, earned))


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
        annual_net, person_childcare_expenses = _childcare_costs(
            spm_unit, period.this_year
        )
        childcare_expenses = annual_net / MONTHS_IN_YEAR
        # OAC 340:10-3-57(h)(1) prohibits diverting income to nonmembers.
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

        deduction = min_(childcare_expenses + adult_care_expenses, total_max_deduction)
        program = program_pay(spm_unit, period)
        if not (program > 0).any():
            return deduction
        # Retain unused care for a parent excluded for immigration status.
        excluded_parent = spm_unit.any(
            person("ok_tanf_left_out_by_age_or_status", period)
            & ~person("is_citizen_or_legal_immigrant", period.this_year)
        )
        ordinary = ordinary_countable_earned_income(spm_unit, period, parameters)
        return where(
            (program > 0) & ~excluded_parent,
            min_(deduction, ordinary - program),
            deduction,
        )
