from policyengine_us.model_api import *
from policyengine_us.variables.gov.states._ui_claim_wages import claim_wages
from policyengine_us.variables.gov.states._ui_wage_records import (
    reaches_multiple,
    ui_wage_record_fits,
    whole_cents,
)
from policyengine_us.variables.gov.states.unemployment_insurance_benefits_already_paid import (
    read_for_known_balance,
)


class wy_ui_monetarily_eligible(Variable):
    """Monetary eligibility for Wyoming Unemployment Insurance.

    The formula also rejects wage inputs that no real four-quarter base period
    could produce: base-period wages and high-quarter wages must meet the
    necessary conditions listed in the _ui_wage_records module docstring. This
    is an input-consistency check, not a statutory test. High-quarter wages
    left at zero make the claimant ineligible.
    """

    value_type = bool
    entity = Person
    label = "Monetarily eligible for Wyoming Unemployment Insurance"
    definition_period = YEAR
    defined_for = StateCode.WY
    reference = (
        # PDF pages 40, 57
        "https://wyoleg.gov/statutes/compress/title27.pdf#page=40",
        "https://wyoleg.gov/InterimCommittee/2025/10-202510166-05DWSMemoandAttachments.pdf#page=3",
        "https://wyoleg.gov/AgencyRules/ARR23-051.pdf#page=25",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.wy.dws.unemployment_insurance.eligibility
        wage_record_fits = ui_wage_record_fits(
            claim_wages(person)("wy_ui_base_period_wages", period),
            claim_wages(person)("wy_ui_high_quarter_wages", period),
        )
        # Compare whole cents: float32 dollars can land on the wrong side of a limit.
        base_period_cents = whole_cents(
            max_(claim_wages(person)("wy_ui_base_period_wages", period), 0)
        )
        high_quarter_cents = whole_cents(
            max_(claim_wages(person)("wy_ui_high_quarter_wages", period), 0)
        )

        # W.S. 27-3-402(c): "A monetary determination at the beginning of a
        # benefit year shall specify if the claimant earned wages in amounts
        # required by W.S. 27-3-306(d)", and DWS rules, chapter 20, section
        # 4(b)(ii), test those wages "as of the effective date of the claim".
        # So the wage floor is read on the day the claimant's benefit year
        # begins.
        def meets_wage_floor_on(q):
            eligibility = q.gov.states.wy.dws.unemployment_insurance.eligibility
            return base_period_cents >= whole_cents(eligibility.min_base_period_wages)

        meets_wage_floor = read_for_known_balance(
            person, period, parameters, "2023-07-02", meets_wage_floor_on
        )
        # Base period wages of 1.4 times high quarter wages cannot come from a
        # single quarter, so this test also covers the DWS two-quarter rule.
        meets_high_quarter_test = reaches_multiple(
            base_period_cents,
            p.high_quarter_multiplier,
            high_quarter_cents,
        )
        received_prior_benefits = person(
            "wy_ui_received_benefits_in_prior_benefit_year", period
        )
        requalification_cents = whole_cents(
            person("wy_ui_wages_since_prior_benefit_year", period)
        )
        wba_cents = whole_cents(person("wy_ui_weekly_benefit_amount", period))
        meets_requalification_test = (~received_prior_benefits) | reaches_multiple(
            requalification_cents, p.requalification_wba_multiplier, wba_cents
        )
        return (
            wage_record_fits
            & meets_wage_floor
            & meets_high_quarter_test
            & meets_requalification_test
        )
