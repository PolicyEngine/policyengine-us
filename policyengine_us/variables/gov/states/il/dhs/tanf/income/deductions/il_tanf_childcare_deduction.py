from datetime import date

from policyengine_us.model_api import *
from policyengine_us.variables.household.expense.childcare.pre_subsidy_childcare_expenses import (
    get_childcare_bill,
)
from policyengine_us.variables.gov.states.vt.dcf.ccfap.vt_ccfap_child_bill import (
    reports_childcare_charge,
)


class il_tanf_childcare_deduction(Variable):
    value_type = float
    entity = SPMUnit
    label = "Illinois Temporary Assistance for Needy Families (TANF) care deduction"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://www.law.cornell.edu/regulations/illinois/Ill-Admin-Code-tit-89-SS-112.143",
        "https://www.dhs.state.il.us/page.aspx?item=15234",  # PM 08-01-02-d
        "https://www.dhs.state.il.us/page.aspx?item=15235",  # WAG 08-01-02-d
    )
    defined_for = StateCode.IL

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.il.dhs.tanf.income.child_care_deduction
        person = spm_unit.members
        dependent = person("is_tax_unit_dependent", period)
        # Per 89 Ill. Adm. Code 112.143(b)(1)(C), care of an incapacitated
        # adult is an exception to direct payment and flows through the
        # care deduction at the age-two-or-older tier.
        incapacitated_adult = person("is_adult", period.this_year) & person(
            "is_incapable_of_self_care", period.this_year
        )
        age = person("age_in_month", period)
        annual_bill = il_tanf_annual_care_bill(spm_unit, period, parameters)
        limit = p.calc(age)

        # PM 08-01-02-d. At intake and on the regular roll, the state
        # usually pays providers directly for children under 13.
        older_dependent = dependent & (age >= 13)
        own_care = max_(person("care_expenses", period, options=[DIVIDE]), 0) * (
            incapacitated_adult | older_dependent
        )
        qualifying = max_(person("il_tanf_qualifying_childcare_expenses", period), 0)
        person_deduction = min_(own_care + qualifying, limit)
        remaining = limit - person_deduction
        room = spm_unit.sum(older_dependent * remaining)
        no_entry = spm_unit.sum(qualifying) == 0
        # An unassigned bill usually covers the younger child's direct
        # payment, so it should not use an older dependent's allowance.
        family_bill = where(
            il_tanf_family_bill_paid_directly(spm_unit, period),
            min_(
                il_tanf_monthly_charge(annual_bill),
                il_tanf_older_dependents_bill(spm_unit, period, remaining),
            ),
            annual_bill / MONTHS_IN_YEAR,
        )
        family_care = no_entry * min_(max_(family_bill, 0), room)
        deduction = spm_unit.sum(person_deduction) + family_care

        return where(
            il_tanf_use_family_care_budget(spm_unit, period),
            il_tanf_intake_care(spm_unit, period, parameters),
            deduction,
        )


def il_tanf_family_bill_paid_directly(spm_unit, period):
    """Under 112.143(b)(1), the state usually pays for care under 13.

    An older dependent's disability leaves the recipient of an unassigned
    bill uncertain, so keep the existing deduction in that case.
    """
    person = spm_unit.members
    year = period.this_year
    dependent = person("is_tax_unit_dependent", period)
    age = person("age_in_month", period)
    special_need = person("is_incapable_of_self_care", year) | person(
        "is_disabled", year
    )
    return (
        (period.start.date >= date(2010, 7, 1))
        & spm_unit("is_tanf_enrolled", period)
        & spm_unit.any(dependent & (age < 13))
        & ~spm_unit.any(dependent & (age >= 13) & special_need)
    )


def il_tanf_annual_care_bill(spm_unit, period, parameters):
    """Before the subsidy list begins, use the gross bill unless net care was entered."""
    year = period.this_year
    ccdf = parameters(year).gov.hhs.ccdf
    if getattr(
        ccdf, "child_care_subsidy_programs", None
    ) is None and not has_input_for_period(
        spm_unit.simulation, "childcare_expenses", year
    ):
        return get_childcare_bill(spm_unit, year, minors_only=True)
    return spm_unit("childcare_expenses", year)


def il_tanf_monthly_charge(annual):
    # Recover annual cents from float32 storage before dividing.
    return np.round(annual.astype(np.float64), 2) / MONTHS_IN_YEAR


def il_tanf_older_dependents_bill(spm_unit, period, remaining):
    """Direct payments cover younger children first. Each older dependent's
    charge uses only their own remaining allowance. Parents report family bills.
    """
    person = spm_unit.members
    year = period.this_year
    charge = max_(
        person("pre_subsidy_childcare_expenses", year), 0
    ) * reports_childcare_charge(person, year)
    older_dependent = (
        person("is_tax_unit_dependent", period)
        & (person("age_in_month", period) >= 13)
        & ~person("is_parent", year)
    )
    return spm_unit.sum(
        older_dependent * min_(il_tanf_monthly_charge(charge), remaining)
    )


def il_tanf_intake_care(spm_unit, period, parameters):
    """112.143(b)(1)(D) allows verified application-month care at intake."""
    person = spm_unit.members
    dependent = person("is_tax_unit_dependent", period)
    incapacitated_adult = person("is_adult", period.this_year) & person(
        "is_incapable_of_self_care", period.this_year
    )
    p = parameters(period).gov.states.il.dhs.tanf.income.child_care_deduction
    limit = p.calc(person("age_in_month", period))
    total_limit = spm_unit.sum(limit * (dependent | incapacitated_adult))
    bill = il_tanf_annual_care_bill(spm_unit, period, parameters)
    expenses = bill / MONTHS_IN_YEAR + add(spm_unit, period, ["care_expenses"])
    return min_(expenses, total_limit)


def il_tanf_use_family_care_budget(spm_unit, period):
    """Keep care before the exemption for earlier or ambiguous applicant bills."""
    applicant = ~spm_unit("is_tanf_enrolled", period)
    if period.start.date < date(2010, 7, 1):
        return applicant
    person = spm_unit.members
    dependent = person("is_tax_unit_dependent", period)
    age = person("age_in_month", period)
    identified = spm_unit.any(
        person("il_tanf_qualifying_childcare_expenses", period) > 0
    )
    return (
        applicant
        & spm_unit.any(dependent & (age < 13))
        & spm_unit.any(dependent & (age >= 13))
        & ~identified
    )
