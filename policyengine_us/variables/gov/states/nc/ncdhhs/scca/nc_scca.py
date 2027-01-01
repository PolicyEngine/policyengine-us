from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.de.dss.poc.de_poc_countable_income import (
    reported as has_entry,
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
        "http://reports.oah.state.nc.us/ncac/title%2010a%20-%20health%20and%20human%20services/chapter%2010%20-%20subsidized%20child%20care/10a%20ncac%2010%20.0203.pdf",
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
        has_own_bill = reported & spm_unit.project(
            spm_unit.any(reported & (charge > 0))
        )
        own_bill = where(has_own_bill, charge, 0)
        family_bill = spm_unit("spm_unit_pre_subsidy_childcare_expenses", year)
        rest = max_(family_bill - spm_unit.sum(own_bill), 0)
        # A no in shares_childcare_bill says that this child takes no part of
        # the family's bill. A blank isn't an answer, and Core fills it with
        # false as soon as anybody in the calculation has an entry.
        sharing = "shares_childcare_bill"
        declined = has_entry(person, sharing, year) & ~person(sharing, year)
        in_split = covered & ~has_own_bill
        # The school-age estimate falls below both the 75% and 83% rates
        # in Chapter 16, III.M. Keep the original split for this family
        # while a pupil would otherwise share at that low estimate.
        pupil_shares = spm_unit.any(
            in_split & ~declined & person("nc_scca_is_school_age", year)
        )
        weight = market_rate * (in_split & (~declined | spm_unit.project(pupil_shares)))
        rest_per_weight = rest / max_(spm_unit.sum(weight), 1)
        bill = (own_bill + spm_unit.project(rest_per_weight) * weight) / MONTHS_IN_YEAR
        payment = nc_scca_payment_after_fee(
            spm_unit, period, min_(max_(bill, 0), market_rate)
        )
        maximum_payment = spm_unit("nc_scca_maximum_payment", period)
        return min_(payment, maximum_payment)
