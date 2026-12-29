from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.vt.dcf.ccfap.vt_ccfap_child_bill import (
    itemizes_childcare_charges,
    reports_childcare_charge,
)


class oh_ccvp_child_charge(Variable):
    value_type = float
    entity = Person
    unit = USD
    label = "Monthly child care charge under the Ohio Child Care Choice Voucher Program"
    documentation = (
        "The person's own charge or, when no one in the SPM unit has a positive "
        "charge of their own, an equal share of the unit's bill. Eligible children in "
        "shares_childcare_bill split it, except anyone in reported free care."
    )
    definition_period = MONTH
    defined_for = StateCode.OH
    reference = "https://dam.assets.ohio.gov/image/upload/childrenandyouth.ohio.gov/For%20Partners/Rules%20and%20Resources/2025/PL_36.pdf#page=2"

    def formula(person, period, parameters):
        # Once anyone in the simulation enters a charge, Core stops splitting
        # every other unit's bill among its children. Split it here, so a
        # family's voucher doesn't depend on how another family enters its bill.
        spm_unit = person.spm_unit
        year = period.this_year
        own_charge = person("pre_subsidy_childcare_expenses", year)
        unit_bill = spm_unit("spm_unit_pre_subsidy_childcare_expenses", year)
        split_bill = (unit_bill > 0) & ~itemizes_childcare_charges(spm_unit, year)
        shares_bill = (
            person("oh_ccap_eligible_child", period)
            & person("shares_childcare_bill", year)
            & ~reports_childcare_charge(person, year)
        )
        share = unit_bill / max_(spm_unit.sum(shares_bill), 1) * shares_bill
        return where(split_bill, share, own_charge) / MONTHS_IN_YEAR
