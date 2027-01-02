from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.de.dss.poc.de_poc_countable_income import (
    reported,
)
from policyengine_us.variables.gov.states.vt.dcf.ccfap.vt_ccfap_child_bill import (
    reports_childcare_charge,
)


def nc_scca_child_bills(spm_unit, year):
    """Each child's own bill, the rest of the family's bill, and who can share it.

    A bill entered for one child stays with that child. An entered 0 means free
    care beside another child's own bill or when another child can take
    the pooled bill. A charge entered for an adult,
    such as the parent who pays, isn't a bill for a child.
    """
    person = spm_unit.members
    charge = person("pre_subsidy_childcare_expenses", year)
    minor = person("age", year) < 18
    entered = reports_childcare_charge(person, year) & minor
    has_own_bill = entered & spm_unit.project(spm_unit.any(entered & (charge > 0)))
    own_bill = where(has_own_bill, charge, 0)
    family_bill = spm_unit("spm_unit_pre_subsidy_childcare_expenses", year)
    own_cents = spm_unit.sum(np.rint(own_bill.astype(np.float64) * 100))
    family_cents = np.rint(family_bill.astype(np.float64) * 100)
    rest = max_(family_cents - own_cents, 0) / 100
    # Core stores False for everyone who gives no answer once someone does.
    sharing = "shares_childcare_bill"
    left_out = reported(person, sharing, year) & ~person(sharing, year)
    free = (
        entered
        & (charge == 0)
        & spm_unit.project(spm_unit.any(minor & ~entered & ~left_out))
    )
    return own_bill, rest, ~has_own_bill & ~left_out & ~free


def nc_scca_payment_after_fee(spm_unit, period, amount):
    person = spm_unit.members
    covered = person("nc_scca_child_care_covered", period)
    fee_waived = person("nc_scca_child_fee_waived", period)
    eligible_amount = amount * covered
    waived = spm_unit.sum(eligible_amount * fee_waived)
    fee_bearing = spm_unit.sum(eligible_amount * ~fee_waived)
    fee = spm_unit("nc_scca_parent_fee", period)
    return waived + max_(fee_bearing - fee, 0)
