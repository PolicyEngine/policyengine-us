from policyengine_us.model_api import *
from policyengine_us.tools.general import has_input_for_period
from policyengine_us.variables.gov.states.dc.dhs.ccsp.eligibility.qualified_activity_or_need.dc_ccsp_caregiver import (
    child_rule,
)
from policyengine_us.variables.gov.states.de.dss.poc.de_poc_countable_income import (
    entered_values,
    reported,
)
from policyengine_us.variables.gov.states.vt.dcf.ccfap.vt_ccfap_child_bill import (
    reports_childcare_charge,
)
from policyengine_us.variables.household.expense.childcare.pre_subsidy_childcare_expenses import (
    annual_charge_cents,
    covered_children_charges,
)


def yearly_subsidy(person, period, parameters):
    """Use the District amount for a blank total, preserving entered zeros."""
    unit = person.spm_unit.reference_entity
    name = "child_care_subsidies"
    amount = unit(name, period)
    if has_input_for_period(person.simulation, name, period):
        # Core stores zero for a family without an entry once another has one.
        # For a blank total, count the family's yearly District subsidy only
        # in years when it would enter the national total for that family alone.
        blank = ~reported(unit, name, period)
        own = "dc_child_care_subsidies"
        programs = parameters(period).gov.hhs.ccdf.child_care_subsidy_programs
        if blank.any() and own in (programs or []):
            amount = where(blank, unit(own, period), amount)
    return unit.project(amount)


def children_with_dc_subsidy(person, period, parameters):
    """Children for whom D.C. pays a child care subsidy in some month of the year."""
    spm_unit = person.spm_unit
    paid = np.zeros(person.count, dtype=bool)
    assisted = yearly_subsidy(person, period, parameters) > 0
    if not assisted.any():
        return paid
    for month in period.get_subperiods(MONTH):
        payable = child_rule(person, month, "dc_ccsp_eligible", "dc_ccsp_payable_child")
        if has_input_for_period(person.simulation, "dc_ccsp_payable_child", month):
            payable = payable & (
                ~reported(person, "dc_ccsp_payable_child", month)
                | person("dc_ccsp_payable_child", month)
            )
        rate = person("dc_ccsp_maximum_subsidy_amount", month)
        # In cents: a fee that uses up the bill leaves no subsidy.
        amount = np.round(spm_unit("dc_ccsp", month), 2)
        paid = paid | (payable & (rate > 0) & (amount > 0))
    return assisted & paid


def family_charges(tax_unit, period, subsidized, cdcc_age_eligible):
    person = tax_unit.members
    bill = annual_charge_cents(
        tax_unit.spm_unit("spm_unit_pre_subsidy_childcare_expenses", period)
    )
    charge = annual_charge_cents(person("pre_subsidy_childcare_expenses", period))
    itemized = reports_childcare_charge(person, period)
    children = cdcc_age_eligible | subsidized
    complete = (
        tax_unit.any(subsidized)
        & ~tax_unit.any(children & ~itemized)
        & (tax_unit.sum(charge * children) == bill)
    )
    return bill, charge, complete


def private_balance(tax_unit, period, subsidized, cdcc_age_eligible, expenses):
    """Deduct the family fee only when all assisted children file together."""
    unit = tax_unit.spm_unit
    count = tax_unit.sum(subsidized)
    together = (count > 0) & (count == unit.sum(subsidized))
    fee = np.zeros(tax_unit.count, dtype=np.float64)
    for month in period.get_subperiods(MONTH):
        paid = np.round(unit("dc_ccsp", month), 2) > 0
        fee += where(paid, annual_charge_cents(unit("dc_ccsp_copay", month)), 0)
    private_count = tax_unit.sum(cdcc_age_eligible & ~subsidized)
    return together, private_count, annual_charge_cents(expenses) - fee


class dc_kccatc(Variable):
    value_type = float
    entity = TaxUnit
    label = "DC keep child care affordable tax credit"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://otr.cfo.dc.gov/sites/default/files/dc/sites/otr/publication/attachments/52926_D-40_12.21.21_Final_Rev011122.pdf#page=67",
        "https://otr.cfo.dc.gov/sites/default/files/dc/sites/otr/publication/attachments/2022_D-40_Booklet_Final_blk_01_23_23_Ordc.pdf#page=59",
        # D.C. Code 47-1806.15(a)(3), (d)(1): the child must be claimed as a
        # dependent on the taxpayer's federal and District returns.
        "https://code.dccouncil.gov/us/dc/council/code/sections/47-1806.15",
        # Apply § 47-1806.15(d)(3) child by child as in Schedule ELC, line 1a.
        "https://otr.cfo.dc.gov/sites/default/files/dc/sites/otr/publication/attachments/2025_D40_Book_082026_v1.pdf#page=71",
        # IRC 152(b)(1).
        "https://www.govinfo.gov/content/pkg/USCODE-2024-title26/html/USCODE-2024-title26-subtitleA-chap1-subchapB-partV-sec152.htm",
    )
    defined_for = StateCode.DC

    def formula(tax_unit, period, parameters):
        p = parameters(period).gov.states.dc.tax.income.credits
        # determine tax unit's income eligibility status
        taxinc = tax_unit("dc_taxable_income_joint", period)
        filing_status = tax_unit("filing_status", period)
        income_eligible = taxinc <= p.kccatc.income_limit[filing_status]
        # determine count of KCCATC age eligible children
        person = tax_unit.members
        # The child must be the taxpayer's dependent on the federal and District
        # returns. A return on which the filer (or, if joint, either spouse)
        # can be claimed as a dependent has no dependents (IRC 152(b)(1)).
        filer_is_dependent = person.tax_unit(
            "head_or_spouse_is_dependent_elsewhere_without_filing_exception", period
        )
        is_dependent = person("is_tax_unit_dependent", period) & ~filer_is_dependent
        age = person("age", period)
        subsidized = children_with_dc_subsidy(person, period, parameters)
        kccatc_age_eligible = is_dependent & (age <= p.kccatc.max_age) & ~subsidized
        kccatc_eligible_count = tax_unit.sum(kccatc_age_eligible)
        # determine count of federal CDCC age eligible children
        cdcc = parameters(period).gov.irs.credits.cdcc.eligibility
        cdcc_age_eligible = is_dependent & (age < cdcc.child_age)
        cdcc_eligible_count = tax_unit.sum(cdcc_age_eligible)
        # calculate KCCATC amount
        max_kccatc = kccatc_eligible_count * p.kccatc.max_amount
        total_care_expenses = tax_unit("tax_unit_childcare_expenses", period)
        ratio = np.zeros_like(cdcc_eligible_count)
        mask = cdcc_eligible_count > 0
        ratio[mask] = kccatc_eligible_count[mask] / cdcc_eligible_count[mask]
        charges, settled = covered_children_charges(
            tax_unit, period, kccatc_age_eligible, p.kccatc.max_age + 1
        )
        kccatc_care_expenses = where(
            settled, tax_unit.sum(charges), total_care_expenses * ratio
        )
        # Only an entered payment can show that a dependent paid part of
        # the bill. When one return enters a payment, Core stores zero for
        # returns that omitted it.
        name = "tax_unit_childcare_expenses"
        payment_entered = reported(tax_unit, name, period)
        entries = entered_values(tax_unit, name, period)
        if entries is not None:
            # A positive entry stored as zero is for another twelve months.
            payment_entered &= (total_care_expenses > 0) | np.array(
                [entry == 0 for entry in entries]
            )
        # Schedule ELC line 1a counts each private place separately. A
        # provider write-off on a subsidized place does not reduce its
        # sibling's bill.
        if subsidized.any():
            bill, charge, complete = family_charges(
                tax_unit, period, subsidized, cdcc_age_eligible
            )
            together, private_count, balance = private_balance(
                tax_unit, period, subsidized, cdcc_age_eligible, total_care_expenses
            )
            kccatc_care_expenses = where(
                together & ~complete,
                max_(balance, 0) * kccatc_eligible_count / max_(private_count, 1) / 100,
                kccatc_care_expenses,
            )
            subsidy = annual_charge_cents(
                tax_unit.value_from_first_person(
                    yearly_subsidy(person, period, parameters)
                )
            )
            paid = annual_charge_cents(total_care_expenses)
            full_payment = ~payment_entered | (paid >= bill - subsidy)
            private = min_(charge, p.kccatc.max_amount * 100) * kccatc_age_eligible
            kccatc_care_expenses = where(
                complete & full_payment,
                tax_unit.sum(private) / 100,
                kccatc_care_expenses,
            )
            # Only one private child can account for the payment after fees.
            kccatc_care_expenses = where(
                complete
                & together
                & payment_entered
                & ~full_payment
                & (private_count == 1)
                & (kccatc_eligible_count == 1)
                & (balance >= 0)
                & (balance <= tax_unit.sum(charge * kccatc_age_eligible)),
                balance / 100,
                kccatc_care_expenses,
            )
        kccatc_care_expenses = where(
            payment_entered,
            min_(kccatc_care_expenses, total_care_expenses),
            kccatc_care_expenses,
        )
        kccatc = min_(max_(kccatc_care_expenses, 0), max_kccatc)
        # return calculated kccatc amount if income eligible
        return income_eligible * kccatc
