from datetime import date

from policyengine_us.model_api import *
from policyengine_us.tools.own_entries import reported
from policyengine_us.variables.household.demographic.person._parent_links import (
    identified_parent,
    linked_child_count,
)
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
        direct = person("il_tanf_care_is_paid_directly", period)
        older_dependent = dependent & (age >= 13) & ~direct
        own_care = max_(person("care_expenses", period, options=[DIVIDE]), 0) * (
            incapacitated_adult | older_dependent
        )
        qualifying = max_(person("il_tanf_qualifying_childcare_expenses", period), 0)
        person_deduction = where(direct, 0, min_(own_care + qualifying, limit))
        remaining = limit - person_deduction
        room = spm_unit.sum(older_dependent * remaining)
        no_entry = spm_unit.sum(qualifying) == 0
        # An unassigned bill usually covers the younger child's direct
        # payment, so it should not use an older dependent's allowance.
        charge = il_tanf_recipient_charges(spm_unit, period)
        bill = il_tanf_monthly_charge(annual_bill)
        has_charge = spm_unit.any(charge > 0)
        paid_directly = spm_unit.any(direct)
        reported_charge = reports_childcare_charge(person, period.this_year)
        non_deductible = (dependent & (age < 13)) | direct
        # The net bill already excludes subsidies paid to providers.
        # Subtract only the part of those charges still in the bill.
        gross_bill = il_tanf_monthly_charge(
            spm_unit("spm_unit_pre_subsidy_childcare_expenses", period.this_year)
        )
        non_deductible_charge = spm_unit.sum(where(non_deductible, charge, 0))
        unpaid_charge = spm_unit.sum(charge) - min_(
            non_deductible_charge, max_(gross_bill - bill, 0)
        )
        uncharged_room = spm_unit.sum(older_dependent * (charge == 0) * remaining)
        balance = where(
            has_charge & ~spm_unit.any(non_deductible & ~reported_charge),
            min_(max_(bill - unpaid_charge, 0), uncharged_room),
            0,
        )
        family_bill = where(
            il_tanf_family_bill_paid_directly(spm_unit, period)
            | paid_directly
            | has_charge,
            min_(
                bill,
                il_tanf_older_dependents_bill(
                    spm_unit, older_dependent, remaining, charge
                )
                + balance,
            ),
            bill,
        )
        family_care = no_entry * min_(max_(family_bill, 0), room)
        deduction = spm_unit.sum(person_deduction) + family_care

        return where(
            il_tanf_use_family_care_budget(spm_unit, period),
            il_tanf_intake_care(spm_unit, period, parameters),
            deduction,
        )


def il_tanf_free_care(person, year):
    return reports_childcare_charge(person, year) & (
        person("pre_subsidy_childcare_expenses", year) == 0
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
    free_care = il_tanf_free_care(person, year)
    special_need = person("is_incapable_of_self_care", year) | person(
        "is_disabled", year
    )
    return (
        (period.start.date >= date(2010, 7, 1))
        & spm_unit("is_tanf_enrolled", period)
        & spm_unit.any(dependent & (age < 13) & ~free_care)
        & ~spm_unit.any(dependent & (age >= 13) & special_need)
    )


def il_tanf_annual_care_bill(spm_unit, period, parameters):
    """Before the subsidy list begins, deduct only an entered subsidy."""
    year = period.this_year
    ccdf = parameters(year).gov.hhs.ccdf
    subsidies_available = getattr(ccdf, "child_care_subsidy_programs", None) is not None
    if subsidies_available:
        bill = spm_unit("childcare_expenses", year)
    else:
        subsidy = 0
        entered = reported(spm_unit, "child_care_subsidies", year)
        if entered.any():
            subsidy = entered * max_(spm_unit("child_care_subsidies", year), 0)
        net = reported(spm_unit, "childcare_expenses", year)
        if net.all():
            return spm_unit("childcare_expenses", year)
        gross = get_childcare_bill(spm_unit, year, minors_only=True)
        bill = max_(gross - subsidy, 0)
        if net.any():
            bill = where(net, spm_unit("childcare_expenses", year), bill)
    # An itemized charge in another family suppresses the automatic split
    # of this family's gross bill. Respect an explicitly entered net zero.
    person = spm_unit.members
    if not has_input_for_period(
        spm_unit.simulation, "pre_subsidy_childcare_expenses", year
    ):
        return bill
    entered = reported(person, "shares_childcare_bill", year)
    marked = entered & person("shares_childcare_bill", year)
    restore = spm_unit.any(marked) & ~reported(spm_unit, "childcare_expenses", year)
    if not restore.any():
        return bill
    gross = spm_unit("spm_unit_pre_subsidy_childcare_expenses", year)
    # A matching itemized share also suppresses the automatic split.
    restore &= ~spm_unit.any(reports_childcare_charge(person, year)) | (
        il_tanf_matching_shares(spm_unit, period, gross, entered, marked)
    )
    if not restore.any():
        return bill
    if subsidies_available:
        subsidy = spm_unit("child_care_subsidies", year)
    return where(restore, max_(gross - subsidy, 0), bill)


def il_tanf_monthly_charge(annual):
    # Recover annual cents from float32 storage before dividing.
    return np.round(annual.astype(np.float64), 2) / MONTHS_IN_YEAR


def il_tanf_matching_shares(spm_unit, period, bill, entered, marked):
    """Complete a partial split only when every entered charge agrees."""
    person = spm_unit.members
    year = period.this_year
    itemized = reports_childcare_charge(person, year)
    dependent = person("is_tax_unit_dependent", period)
    excluded = (dependent & (person("age_in_month", period) < 13)) | person(
        "il_tanf_care_is_paid_directly", period
    )
    # Compare annual cents before dividing into monthly shares.
    amount = person("pre_subsidy_childcare_expenses", year)
    cents = np.rint(amount.astype(np.float64) * 100)
    total = np.rint(bill.astype(np.float64) * 100)
    matches = cents * spm_unit.project(spm_unit.sum(marked)) == spm_unit.project(total)
    return (
        spm_unit("is_tanf_enrolled", period)
        & spm_unit.any(marked & itemized & (cents > 0))
        & spm_unit.any(marked & ~itemized)
        & ~spm_unit.any(excluded & (~entered | marked))
        & ~spm_unit.any(marked & (~dependent | (itemized & ~matches)))
        & ~spm_unit.any(~marked & itemized & (cents > 0))
    )


def il_tanf_recipient_charges(spm_unit, period):
    """A calculated split names no recipient."""
    person = spm_unit.members
    year = period.this_year
    reported_charge = reports_childcare_charge(person, year)
    charge = max_(person("pre_subsidy_childcare_expenses", year), 0) * reported_charge
    # A dependent parent's charge may cover a child with no entry.
    # A reported zero settles that child's bill, just like a positive charge.
    linked = linked_child_count(person, year)
    missing = linked_child_count(person, year, ~reported_charge) > 0
    young_missing = person.spm_unit.any((person("age", year) < 13) & ~reported_charge)
    reporter = missing | (
        identified_parent(person, year) & (linked == 0) & young_missing
    )
    recipient = person("is_tax_unit_dependent", period) & ~reporter
    charge = il_tanf_monthly_charge(charge) * recipient
    entered = reported(person, "shares_childcare_bill", year)
    if not entered.any():
        return charge
    marked = entered & person("shares_childcare_bill", year)
    all_recipients = spm_unit.any(marked) & ~spm_unit.any(marked & ~recipient)
    use_shares = all_recipients & ~spm_unit.any(charge > 0)
    # A dependent parent named alone receives the care, even when the
    # linked baby has no charge. An unassigned parent's bill stays ambiguous.
    sole_parent = (
        marked
        & reporter
        & person("is_tax_unit_dependent", period)
        & (person("age_in_month", period) >= 13)
        & ~reported_charge
    )
    count = spm_unit.sum(marked)
    use_shares |= (
        spm_unit("is_tanf_enrolled", period)
        & (count == 1)
        & spm_unit.any(sole_parent)
        & ~spm_unit.any(charge > 0)
    )
    bill = spm_unit("spm_unit_pre_subsidy_childcare_expenses", year)
    use_net = (bill == 0) & reported(spm_unit, "childcare_expenses", year)
    if use_net.any():
        bill = where(use_net, spm_unit("childcare_expenses", year), bill)
    use_shares |= il_tanf_matching_shares(spm_unit, period, bill, entered, marked)
    share = il_tanf_monthly_charge(bill) / max_(count, 1)
    return where(
        spm_unit.project(use_shares) & marked,
        spm_unit.project(share),
        charge,
    )


def il_tanf_older_dependents_bill(spm_unit, older_dependent, remaining, charge):
    """Apply each older dependent's remaining allowance before pooling."""
    return spm_unit.sum(older_dependent * min_(charge, remaining))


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
    bill = il_tanf_monthly_charge(
        il_tanf_annual_care_bill(spm_unit, period, parameters)
    )
    own = max_(person("care_expenses", period, options=[DIVIDE]), 0) * (
        dependent | incapacitated_adult
    )
    family = min_(bill + spm_unit.sum(own), total_limit)
    charge = il_tanf_recipient_charges(spm_unit, period)
    qualifying = max_(person("il_tanf_qualifying_childcare_expenses", period), 0)
    # A qualifying expense may also appear in the same person's charge.
    capped = min_(own + qualifying, limit)
    left = limit - capped
    overlap = spm_unit.sum(min_(charge, qualifying))
    additional = min_(
        max_(bill - overlap, 0),
        spm_unit.sum(min_(max_(charge - qualifying, 0), left)),
    )
    # A charge above its limit cannot use somebody else's allowance.
    rest = max_(bill - spm_unit.sum(max_(charge, qualifying)), 0)
    uncharged = (dependent | incapacitated_adult) & (charge == 0)
    unnamed = min_(where(rest < 0.005, 0, rest), spm_unit.sum(left * uncharged))
    itemized = spm_unit.sum(capped) + additional + unnamed
    # A dependent parent can report a separate, unassigned family bill.
    # Keep that intake budget when only the grant expenses are itemized.
    family_reporter = (
        spm_unit.any(dependent & identified_parent(person, period.this_year))
        & reported(spm_unit, "childcare_expenses", period.this_year)
        & ~spm_unit.any(charge > 0)
    )
    return where(
        spm_unit.any((charge > 0) | (qualifying > 0)),
        where(family_reporter, max_(family, itemized), itemized),
        family,
    )


def il_tanf_use_family_care_budget(spm_unit, period):
    """Keep care before the exemption for earlier or ambiguous applicant bills."""
    applicant = ~spm_unit("is_tanf_enrolled", period)
    person = spm_unit.members
    if period.start.date < date(2010, 7, 1):
        return applicant & ~spm_unit.any(
            person("il_tanf_care_is_paid_directly", period)
        )
    dependent = person("is_tax_unit_dependent", period)
    age = person("age_in_month", period)
    identified = spm_unit.any(
        (person("il_tanf_qualifying_childcare_expenses", period) > 0)
        | (il_tanf_recipient_charges(spm_unit, period) > 0)
        | person("il_tanf_care_is_paid_directly", period)
    )
    return (
        applicant
        & spm_unit.any(dependent & (age < 13))
        & spm_unit.any(dependent & (age >= 13))
        & ~identified
    )
