from contextlib import ExitStack

from policyengine_us.model_api import *
from policyengine_us.tools.period_branch import temporary_override_branch
from policyengine_us.variables.gov.ssa.ssi._combined_coverage_supplement import (
    COMBINED_COVERAGE,
)
from policyengine_us.variables.gov.ssa.ssi._ssi_state_supplement import (
    federal_supplement_payment,
)
from policyengine_us.variables.gov.states.hi.dhs.oss._hi_oss_budget_month import (
    hi_oss_budget_month_payment,
)
from policyengine_us.variables.gov.states.hi.dhs.oss.hi_oss_eligible import (
    _hi_oss_standard,
)


class hi_oss(Variable):
    value_type = float
    entity = Person
    label = "Hawaii Optional State Supplementation"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.HI
    reference = (
        "https://secure.ssa.gov/apps10/poms.nsf/lnx/0501415200SF",
        "https://secure.ssa.gov/POMS.NSF/lnx/0501415057",
        "https://secure.ssa.gov/apps10/poms.nsf/lnx/0501415058#e",
        "https://www.ecfr.gov/current/title-20/chapter-III/part-416/subpart-T/section-416.2025",
        "https://www.ecfr.gov/current/title-20/chapter-III/part-416/subpart-T/section-416.2020",
        "https://secure.ssa.gov/apps10/poms.nsf/lnx/0502001010",
        "https://secure.ssa.gov/apps10/poms.nsf/lnx/0502005001",
        "https://secure.ssa.gov/apps10/poms.nsf/lnx/0502005005",
        "https://secure.ssa.gov/apps10/poms.nsf/lnx/0502005010",
        "https://secure.ssa.gov/apps10/poms.nsf/lnx/0501320150",
        "https://www.ecfr.gov/current/title-20/section-416.420",
        "https://www.ecfr.gov/current/title-20/section-416.1163",
    )

    def formula(person, period, parameters):
        payment = _hi_payment(person, period, parameters)
        combined = person(COMBINED_COVERAGE, period)
        if not combined.any():
            return payment
        # Compare the same living arrangement in the award and budget months.
        off = np.zeros(person.count, dtype=bool)
        months = [period]
        if period.start.month <= 2:
            months.extend([period.last_month, period.offset(-2, "month")])
        with ExitStack() as stack:
            branch = person.simulation
            for month in months:
                branch = stack.enter_context(
                    temporary_override_branch(
                        branch,
                        f"hi_oss_before_limit_{month}",
                        month,
                        {COMBINED_COVERAGE: off},
                    )
                )
            return where(
                combined, _hi_payment(branch.person, period, parameters), payment
            )


def _hi_payment(person, period, parameters):
    # Apply the eligibility ceiling on the same basis as the award.
    eligible = person("hi_oss_eligible", period)
    if not eligible.any():
        return 0
    # SI 02005.001 E.2 generally uses income from two months earlier for
    # payment. This month's income stands in for it. A yearly income gives
    # the same amount unless an exclusion runs out or shelter support changes
    # in between. hi_oss_budget_month_payment covers January and February.
    standard = _hi_oss_standard(person, period, parameters)
    income = person("ssi_countable_income_monthly", period)
    federal = person("ssi_amount_if_eligible", period)
    payment = standard - max_(income - federal, 0)

    # Compare the two awards before federal rounding (SI 01320.430 D).
    own_balance = person("uncapped_ssi_without_spousal_deeming", period)
    own_payment = person("hi_oss_payment_amount", period) + min_(own_balance, 0)
    deeming = person("is_ssi_spousal_deeming_applies_monthly", period)
    payment = where(deeming, min_(payment, own_payment), payment)
    # SI 02001.010 A discards digits after mills. Restore a mill
    # only within the storage error of a float32 income or rate,
    # e.g. $1,822.999 stored as $1,822.9990234375.
    error = np.spacing(max_(income, standard).astype(np.float32)) / 2
    mills = np.round(payment.astype(float), 3)
    payment = where(
        np.abs(payment - mills) <= error, np.nextafter(mills, np.inf), payment
    )
    payment = hi_oss_budget_month_payment(person, period, parameters, payment)
    # SI 02005.001 F.1: a state-only award requires no federal
    # payment. Federal nonreceipt alone does not waive that award.
    federal_payable = person("uncapped_ssi", period) > 0
    take_up = (
        ~federal_payable | person("takes_up_ssi_if_eligible", period.this_year)
    ) & ~person("hi_oss_waived", period)
    return eligible * take_up * federal_supplement_payment(payment, parameters, period)
