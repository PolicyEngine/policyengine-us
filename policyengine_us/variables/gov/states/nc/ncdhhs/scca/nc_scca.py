from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
)
from policyengine_us.variables.gov.states.nc.ncdhhs.scca._payment import (
    nc_scca_payment_after_fee,
)
from policyengine_us.variables.gov.states.vt.dcf.ccfap.vt_ccfap_child_bill import (
    reports_childcare_charge,
)


class nc_scca(Variable):
    value_type = float
    entity = SPMUnit
    label = "North Carolina Subsidized Child Care Assistance Program"
    unit = USD
    definition_period = MONTH
    defined_for = "nc_scca_entry_eligible"

    reference = (
        "https://policies.ncdhhs.gov/wp-content/uploads/Chapter-9-CN4-25-Recipient-Choice-and-Voucher-Procedures-BLACK.pdf#page=6",
        "https://policies.ncdhhs.gov/wp-content/uploads/Chapter-16-BLACK-CN-26-05-Payment-Policies.pdf#page=5",
    )

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        year = period.this_year
        market_rate = person("nc_scca_market_rate", period)
        covered = person("nc_scca_child_care_covered", period)
        # A bill entered for one child stays with that child. The rest of the
        # family's bill belongs to the other children whose care is covered, in
        # proportion to their rates, so it is paid up to the sum of those rates.
        # An entered 0 means free care only beside another child's own bill. A
        # charge entered for an adult, such as the parent who pays, isn't a bill
        # for a child.
        charge = person("pre_subsidy_childcare_expenses", year)
        reported = reports_childcare_charge(person, year) & (person("age", year) < 18)
        family_bill = spm_unit("spm_unit_pre_subsidy_childcare_expenses", year)
        # A minor parent can report the family total as payer. Keep any
        # charge for their own covered care, or for a different amount.
        units = spm_unit.members_entity_id
        payer = np.zeros(person.count, dtype=bool)
        for parent in co_resident_parent_indices(person, year):
            linked = covered & (parent >= 0) & (units[parent] == units)
            payer[parent[linked]] = True
        cents = np.rint(charge.astype(np.float64) * 100)
        total = spm_unit.project(np.rint(family_bill.astype(np.float64) * 100))
        reported &= ~(payer & ~covered & (total > 0) & (cents == total))
        has_own_bill = reported & spm_unit.project(
            spm_unit.any(reported & (charge > 0))
        )
        own_bill = where(has_own_bill, charge, 0)
        rest = max_(family_bill - spm_unit.sum(own_bill), 0)
        weight = market_rate * (covered & ~has_own_bill)
        rest_per_weight = rest / max_(spm_unit.sum(weight), 1)
        bill = (own_bill + spm_unit.project(rest_per_weight) * weight) / MONTHS_IN_YEAR
        payment = nc_scca_payment_after_fee(
            spm_unit, period, min_(max_(bill, 0), market_rate)
        )
        maximum_payment = spm_unit("nc_scca_maximum_payment", period)
        return min_(payment, maximum_payment)
