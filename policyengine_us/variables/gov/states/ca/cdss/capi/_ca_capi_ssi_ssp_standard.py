from datetime import date

from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi.eligibility.income._annual_input import (
    annual_input,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.income._apply_ssi_exclusions import (
    _apply_ssi_exclusions_monthly,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.income._monthly_input import (
    monthly_input,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.income._ssi_student_exclusion import (
    ssi_student_exclusion,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.income.ssi_blind_or_disabled_working_student_exclusion_monthly import (
    ssi_student_budget_earnings,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.resources.deemed._ssi_spouses import (
    _ssi_couple_total,
    _ssi_spouse_index,
)
from policyengine_us.variables.gov.states.ca.cdss.state_supplement._ca_state_supplement_rates import (
    ca_in_title_xix_facility,
    ca_state_supplement_rates,
)


def ca_capi_couple_computation(person, period):
    """Identify potential CAPI couples before checking the spouse's payment.

    MPP 49-005(e)(3) includes both CAPI and SSI/SSP spouses. A single
    facility resident is computed separately (20 CFR 416.414(b)(3)).
    """
    abd = person("is_ssi_aged_blind_disabled", period.this_year)
    pair = _ssi_couple_total(person, period.this_year, abd.astype(int)) == 2
    in_facility = ca_in_title_xix_facility(person, period)
    one_in_facility = (
        _ssi_couple_total(person, period.this_year, in_facility.astype(int)) == 1
    )
    return pair & ~one_in_facility


def ca_capi_eligible_couple(person, period):
    """Whether both spouses get CAPI, or one does and the other SSI or SSP.

    MPP 49-005(e)(3) makes them eligible spouses. A spouse who is paid
    neither is an ineligible spouse (MPP 49-005(i)(2)).
    """
    year = period.this_year
    capi = person("ca_capi_eligible_person", year).astype(int)
    recipients = _ssi_couple_total(person, year, capi)
    paid = _ssi_couple_total(person, year, ca_capi_spouse_ssi_ssp(person, period)) > 0
    return ca_capi_couple_computation(person, period) & (
        (recipients == 2) | ((recipients == 1) & paid)
    )


def ca_capi_student_exclusion(person, period, parameters, couple_test):
    """Share one student exclusion between the spouses ``couple_test`` names.

    SSI pays these spouses separately, so its own amount holds a full
    exclusion for each (POMS SI 00820.510 E). An entered one is kept.
    """
    own = person("ssi_blind_or_disabled_working_student_exclusion_monthly", period)
    if (
        not np.any(own)
        or monthly_input(
            person, period, "ssi_blind_or_disabled_working_student_exclusion_monthly"
        )
        is not None
        or annual_input(
            person, period, "ssi_blind_or_disabled_working_student_exclusion"
        )
        is not None
    ):
        return own
    shared = ssi_student_exclusion(
        person,
        period,
        parameters,
        lambda month: ssi_student_budget_earnings(person, month),
        couple_test=couple_test,
    )
    return where(couple_test(person, period), shared, own).astype(own.dtype)


def ca_capi_income_budgets(
    person, period, parameters, other_unearned=0, couple_student_exclusion=None
):
    """Apply one set of SSI exclusions per budget (MPP 49-035.12).

    The first budget is the person's own, with their own student exclusion.
    The second is the couple's.
    """
    # SSI's wages, less a spouse's excess business loss (SI 00820.210 B.2.c).
    wages = person("ssi_earned_income_after_spousal_loss", period)
    student_exclusion = person(
        "ssi_blind_or_disabled_working_student_exclusion_monthly", period
    )
    if couple_student_exclusion is None:
        couple_student_exclusion = student_exclusion
    earned = max_(0, wages - student_exclusion)
    couple_earned = max_(0, wages - couple_student_exclusion)
    unearned = person("ssi_unearned_income", period) + other_unearned
    own = _apply_ssi_exclusions_monthly(earned, unearned, parameters, period)
    combined = _apply_ssi_exclusions_monthly(
        _ssi_couple_total(person, period.this_year, couple_earned),
        _ssi_couple_total(person, period.this_year, unearned),
        parameters,
        period,
    )
    return own, combined


def ca_spouse_receives_capi(person, period, parameters):
    """Test for a positive CAPI balance before deeming (SI 01320.141 A).

    Reading CAPI payments here would recurse through SSI. Compare the
    couple budget with the SSI/SSP due on own income. This preliminary
    budget omits ISM because the presumed maximum depends on deeming.

    The rules are circular when deeming itself leaves a positive CAPI
    balance. SSI deems and CAPI pays the rest, so together with SSP the
    couple receives its standard less its countable income.
    """
    # MPP 49-005(b) sets the earliest possible CAPI payment date.
    if period.start.date < date(1998, 12, 1):
        return np.zeros(person.count, dtype=bool)
    spouse = _ssi_spouse_index(person, period.this_year)
    candidate = (spouse >= 0) & person("ca_capi_eligible_person", period.this_year)[
        np.maximum(spouse, 0)
    ]
    if not np.any(candidate):
        return candidate
    # Use the spouse's resource test even if the spouses have separate
    # SPM units. The full CAPI test reads the payment and would recurse.
    resources = person.spm_unit("ca_capi_resource_eligible", period.this_year)
    candidate = candidate & resources[np.maximum(spouse, 0)]
    # The payment can't be read here either, so the couple always shares the
    # student exclusion. A spouse who is paid nothing gets nothing either way.
    student_exclusion = ca_capi_student_exclusion(
        person, period, parameters, ca_capi_couple_computation
    )
    own, combined = ca_capi_income_budgets(
        person, period, parameters, couple_student_exclusion=student_exclusion
    )
    individual, couple = ca_capi_ssi_ssp_standard(person, period, parameters)
    offset = parameters(period).gov.states.ca.cdss.capi.payment_standard_offset
    standard = couple - offset.mixed_couple
    used = combined + max_(individual - own, 0)
    tolerance = min_(2 * np.spacing(standard.astype(np.float32)), 0.005)
    return (
        candidate
        & ca_capi_couple_computation(person, period)
        & (standard - used > tolerance)
    )


def ca_capi_spouse_ssi_ssp(person, period):
    """Return the SSI and state supplement paid to the person's spouse.

    Only a spouse, as SSI's spouse test identifies one, who is not
    CAPI-eligible counts.
    """
    spouse_index = _ssi_spouse_index(person, period.this_year)
    safe_spouse = np.maximum(spouse_index, 0)
    spouse = (spouse_index >= 0) & ~person("ca_capi_eligible_person", period.this_year)[
        safe_spouse
    ]
    payment = add(person, period, ["ssi", "ca_state_supplement_person"])
    return payment[safe_spouse] * spouse


def ca_capi_ssi_ssp_standard(person, period, parameters):
    """Return a person's monthly SSI/SSP individual and couple standards.

    CAPI equals SSI/SSP (WIC 18941), so each standard is the federal amount for
    the living arrangement plus California's share. Each spouse in a joint
    computation supplies half of the couple total, half the couple amount per
    person in non-medical out-of-home care (MPP 49-050.24).
    """
    fbr = parameters(period).gov.ssa.ssi.amount
    joint = ca_capi_couple_computation(person, period)
    individual_rate, couple_rate = ca_state_supplement_rates(
        person, period, parameters, joint
    )
    medical_facility = ca_in_title_xix_facility(person, period)
    # NOTE: the state shares before 2013 are the 1991 totals in WIC 12200 less
    # the 1991 federal rates (issue 10480).
    individual = individual_rate + where(
        medical_facility, fbr.medical_facility, fbr.individual
    )
    couple_federal = where(medical_facility, 2 * fbr.medical_facility, fbr.couple)
    couple = couple_federal + where(
        joint, _ssi_couple_total(person, period.this_year, couple_rate / 2), couple_rate
    )
    return individual, couple
