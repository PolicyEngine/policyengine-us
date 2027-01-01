from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.de.dss.poc.de_poc_countable_income import (
    entered_values,
    reported,
)
from policyengine_us.variables.household.expense.childcare.pre_subsidy_childcare_expenses import (
    covered_children_charges,
)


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
        kccatc_age_eligible = is_dependent & (age <= p.kccatc.max_age)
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
        kccatc_care_expenses = where(
            payment_entered,
            min_(kccatc_care_expenses, total_care_expenses),
            kccatc_care_expenses,
        )
        kccatc = min_(max_(kccatc_care_expenses, 0), max_kccatc)
        # return calculated kccatc amount if income eligible
        return income_eligible * kccatc
