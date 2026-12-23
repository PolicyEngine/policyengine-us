from policyengine_us.model_api import *
from policyengine_us.tools.general import has_input_for_period
from policyengine_us.variables.gov.states.tx.twc.ccs.tx_ccs import (
    get_tx_ccs_gross_expenses,
)
from policyengine_us.variables.gov.states.vt.dcf.ccfap.vt_ccfap_child_bill import (
    restore_vt_pooled_bill,
)


class pre_subsidy_childcare_expenses(Variable):
    value_type = float
    entity = Person
    label = "Pre subsidy child care expenses"
    definition_period = YEAR
    # Keep omitted entries numerically zero but distinct from reported free care.
    default_value = -0.0
    unit = USD

    def formula(person, period, parameters):
        # Split the SPM unit's bill evenly among the members it pays for.
        spm_unit = person.spm_unit
        bill = spm_unit("spm_unit_pre_subsidy_childcare_expenses", period)
        shares_bill = person("shares_childcare_bill", period)
        sharers = spm_unit.sum(shares_bill)
        # avoid array divide-by-zero warning by not using where() function
        # see the following GitHub issue for more details:
        # https://github.com/PolicyEngine/policyengine-us/issues/2494
        share = np.zeros_like(bill)
        mask = sharers > 0
        share[mask] = bill[mask] / sharers[mask]
        return share * shares_bill


def get_minors_childcare_charge(person, period):
    """Each person's pre-subsidy charge, less an 18-year-old's split of a bill.

    Child care programs test whether they cover an 18-year-old. Cash, food,
    housing and energy programs that deduct child care set other tests for one
    (school attendance, assistance unit membership, who counts as
    incapacitated), and their formulas don't apply those tests yet. They read
    this charge, which leaves out the part of the SPM unit's bill that goes to
    an 18-year-old. A charge entered for a person passes through, whatever the
    person's age.
    """
    charge = person("pre_subsidy_childcare_expenses", period)
    # A month reads its calendar year. A year keeps its own period, which can
    # start in any month, as an input for it does.
    year = period.this_year if period.unit == MONTH else period
    if has_input_for_period(person.simulation, "pre_subsidy_childcare_expenses", year):
        return charge
    return charge * person("is_child", year)


def get_childcare_bill(spm_unit, period, minors_only=False):
    """Annual cost before subsidies.

    Texas adds its CCS provider charges. Vermont keeps a unit's pooled bill when
    someone else's entered charge would drop it.
    """
    person = spm_unit.members
    if minors_only:
        charge = get_minors_childcare_charge(person, period)
    else:
        charge = person("pre_subsidy_childcare_expenses", period)
    bill = spm_unit.sum(charge)
    state = spm_unit.household("state_code", period)
    in_texas = state == StateCode.TX
    if in_texas.any():
        bill = where(in_texas, get_tx_ccs_gross_expenses(spm_unit, period), bill)
    in_vermont = state == StateCode.VT
    if in_vermont.any():
        restored = restore_vt_pooled_bill(spm_unit, period, bill, minors_only)
        bill = where(in_vermont, restored, bill)
    return bill
