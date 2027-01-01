from policyengine_us.model_api import *
from policyengine_us.variables.gov.states._ui_claim_wages import claim_wages
from policyengine_us.variables.gov.states._ui_wage_records import (
    nearest_cents,
    ui_wage_record_fits,
)
from policyengine_us.variables.gov.states.ks.dol.unemployment_insurance._weekly_benefit_amount import (
    wages_left,
)


class ks_ui_monetarily_eligible(Variable):
    documentation = """
    Monetarily eligible for Kansas Unemployment Insurance: base-period wages of
    at least 30 times the weekly benefit amount, and wages in more than one
    quarter (K.S.A. 44-705(e)).

    A claimant who falls short of ks_ui_meets_requalifying_test can lose wages
    under the same section. Both tests then use the wages left, entered
    in the three inputs whose names end in "after_removal", and the weekly
    benefit amount they give. If the highest quarter or the number of quarters is
    left blank, the model works it out where the other entries settle what the
    claim pays (infer_wages_left). As the model reads the law, the full record need
    not meet the two tests, and a claimant who meets the requalifying test
    keeps the full record, even if it is the one that fails.

    A claimant who was paid in the earlier benefit year must also have pay for
    some work since that year began: a cent or more in either
    unemployment_insurance_wages_since_prior_benefit_year or
    unemployment_insurance_insured_wages_since_prior_benefit_year. Federal law
    requires a state's law to ask such a claimant for work (26 U.S.C.
    § 3304(a)(7)). Asking for it here is the model's choice. ks_ui explains.

    The formula also rejects wage inputs that no real four-quarter base period
    could produce: base-period wages, high-quarter wages and the number of
    quarters with wages must meet the necessary conditions listed in the
    _ui_wage_records module docstring. High-quarter wages left at zero make
    the claimant ineligible. For a claimant who falls short, the full record
    and the wages left must each meet the conditions, and the two are compared
    to catch typing errors:
    - The highest quarter, the total and the number of quarters left can't be
      larger than the full record's.
    - If quarters disappear, the total must fall by more than the highest
      quarter does, by at least a cent for each quarter that disappears. Half a
      cent is enough for wages carried over into a later year, because a cent
      shrinks when incomes fall.
    - If none disappears, the total must fall by at least as much as the
      highest quarter, less a dollar. The dollar covers amounts that were
      rounded before they were entered.
    These are input-consistency checks, not statutory tests, and they do not
    catch every record that could not happen.
    """

    value_type = bool
    entity = Person
    label = "Monetarily eligible for Kansas Unemployment Insurance"
    definition_period = YEAR
    defined_for = StateCode.KS
    reference = (
        "https://www.ksrevisor.gov/statutes/chapters/ch44/044_007_0005.html",
        "https://www.law.cornell.edu/uscode/text/26/3304",
        # U.S. Department of Labor, Unemployment Insurance Program Letter 18-92
        "https://www.dol.gov/sites/dolgov/files/ETA/advisories/UIPL/1992/uipl_1892.html",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.ks.dol.unemployment_insurance.eligibility
        meets_test = person("ks_ui_meets_requalifying_test", period)
        high = claim_wages(person)("ks_ui_high_quarter_wages", period)
        total = claim_wages(person)("ks_ui_base_period_wages", period)
        quarters = person("ks_ui_quarters_with_wages", period)
        total_left, high_left, quarters_left = wages_left(person, period, parameters)
        # The wages that the claim rests on.
        high_used = where(meets_test, high, high_left)
        total_used = where(meets_test, total, total_left)
        quarters_used = where(meets_test, quarters, quarters_left)
        records_fit = ui_wage_record_fits(
            total, high, quarters_with_wages=quarters
        ) & ui_wage_record_fits(
            total_used, high_used, quarters_with_wages=quarters_used
        )
        # Taking wages out can't raise the highest quarter, the total or the count.
        # A quarter that disappears had at least a cent, on top of what the highest
        # quarter lost. A cent shrinks if the wages carry into a year in which incomes
        # fell, so half a cent is enough for amounts that are not in whole cents. If no
        # quarter disappears, allow a dollar for amounts that were rounded before they
        # were entered.
        high_fall = high - high_left
        total_fall = total - total_left
        quarters_lost = quarters - quarters_left
        have_grown = False
        for wages in (high, high_left, total, total_left):
            have_grown = have_grown | (np.abs(wages - np.round(wages, 2)) > 1e-6)
        cent = where(have_grown, 0.005, 0.01)
        least_other_fall = where(quarters_lost > 0, quarters_lost * cent, -1)
        left_fits_full = (
            (high_fall >= -0.005)
            & (total_fall >= -0.005)
            & (quarters_lost >= 0)
            & (total_fall - high_fall >= least_other_fall - 1e-6)
        )
        # 26 U.S.C. 3304(a)(7): pay for any work since the earlier year began.
        pay_since = max_(
            person(
                "unemployment_insurance_insured_wages_since_prior_benefit_year", period
            ),
            person("unemployment_insurance_wages_since_prior_benefit_year", period),
        )
        was_paid = person(
            "unemployment_insurance_received_in_prior_benefit_year", period
        )
        has_worked_since = ~was_paid | (nearest_cents(pay_since) > 0)
        wba = person("ks_ui_weekly_benefit_amount", period)
        return (
            records_fit
            & (meets_test | left_fits_full)
            & has_worked_since
            & (total_used >= p.wba_multiplier * wba)
            & (quarters_used >= p.quarters_with_wages)
        )
