from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi.eligibility.resources.deemed._ssi_spouses import (
    _ssi_couple_total,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.income._apply_ssi_exclusions import (
    _apply_ssi_exclusions,
)


class mn_msa_net_income_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Minnesota Supplemental Aid net income eligible"
    definition_period = MONTH
    defined_for = StateCode.MN
    reference = (
        "https://www.revisor.mn.gov/statutes/cite/256D.425#stat.256D.425.1",
        "https://www.revisor.mn.gov/statutes/cite/256D.435",
        "https://www.revisor.mn.gov/statutes/cite/256D.44",
        "https://www.dhs.state.mn.us/main/groups/county_access/documents/pub/mndhs-073585.pdf#page=2",
    )

    def formula(person, period, parameters):
        # Countable-income logic intentionally duplicates mn_msa_person to
        # avoid a defined_for cycle (mn_msa_person is gated on
        # mn_msa_eligible_person, which depends on this variable). Keep the
        # two formulas in sync when changing income treatment.
        # Per House Research Oct 2024 p.3 and CM 0018.18: for SSI recipients,
        # MSA's net-income calc counts the full federal SSI FBR as gross
        # unearned income and applies only the $20 general disregard
        # (federal SSI already consumed the $65 + 1/2 earned disregards).
        # Non-SSI track recipients get the standard $20 + $65 + 1/2
        # disregards on actual earned and unearned income.
        # Section 256D.435 Subd. 4a adopts SSI income exclusions, including
        # the salary-reduction premium exclusion already in ssi_earned_income.
        # FLA-D recipients are exempt from the $20 disregard so the formula
        # collapses to FBR + unearned vs PNA.
        arrangement = person("mn_msa_payment_category", period)
        LA = arrangement.possible_values
        is_couple = LA.is_couple(arrangement)
        is_medicaid_facility = arrangement == LA.MEDICAID_FACILITY
        ssi = person("ssi_before_combined_limit", period)
        receives_ssi = ssi > 0
        ssi_fbr = person("ssi_amount_if_eligible_before_combined_limit", period)
        p = parameters(period).gov.ssa.ssi.income.exclusions
        disregard = where(is_medicaid_facility, 0, p.general)
        # Minn. Stat. 256D.435 subd. 4a gives MSA the income exclusions "used
        # to determine benefits for Supplemental Security Income", so SSI's
        # interest and dividend exclusion (42 U.S.C. 1382a(b)(23)) applies
        # and ssi_unearned_income leaves them out. Combined Manual 0017.15.42
        # counts them for MSA. Minn. Stat. 256P.06 subd. 3(2)(i) includes
        # them in the gross amount that subd. 1 starts from, so
        # mn_msa_gross_income, for the gross income test, keeps them.
        # Candidate: us-mn:msa-interest-and-dividends until registered.
        raw_unearned = add(
            person,
            period,
            [
                "ssi_unearned_income",
                "ssi_unearned_income_deemed_from_ineligible_spouse_monthly",
                "ssi_unearned_income_deemed_from_ineligible_parent_monthly_before_combined_limit",
            ],
        )

        # § 256D.435 subds. 1 and 5. For grandfathered community couples
        # the FBR replaces actual income, even when housing changes the rate.
        grandfathered = LA.is_grandfathered(person("mn_msa_living_arrangement", period))
        couple_unearned = where(
            grandfathered, 0, _ssi_couple_total(person, period.this_year, raw_unearned)
        )
        couple_ssi_countable = max_(
            _ssi_couple_total(person, period.this_year, ssi_fbr)
            + couple_unearned
            - disregard,
            0,
        )
        individual_ssi_countable = max_(ssi_fbr + raw_unearned - disregard, 0)
        ssi_countable = where(is_couple, couple_ssi_countable, individual_ssi_countable)

        # Non-SSI track: federal $20 + $65 + 1/2 disregards on actual
        # earned and unearned. _apply_ssi_exclusions takes annual amounts
        # and returns annual countable; convert to monthly.
        annual_earned = add(
            person,
            period.this_year,
            [
                "ssi_earned_income",
                "ssi_earned_income_deemed_from_ineligible_spouse_monthly",
            ],
        )
        annual_unearned = add(
            person,
            period.this_year,
            [
                "ssi_unearned_income",
                "ssi_unearned_income_deemed_from_ineligible_spouse_monthly",
                "ssi_unearned_income_deemed_from_ineligible_parent_monthly_before_combined_limit",
            ],
        )
        couple_earned = _ssi_couple_total(person, period.this_year, annual_earned)
        couple_unearned = _ssi_couple_total(person, period.this_year, annual_unearned)
        couple_non_ssi_countable = (
            _apply_ssi_exclusions(couple_earned, couple_unearned, parameters, period)
            / MONTHS_IN_YEAR
        )
        individual_non_ssi_countable = (
            _apply_ssi_exclusions(annual_earned, annual_unearned, parameters, period)
            / MONTHS_IN_YEAR
        )
        non_ssi_countable = where(
            is_couple, couple_non_ssi_countable, individual_non_ssi_countable
        )

        # For couples both ssi_countable and non_ssi_countable are already
        # aggregated over the recipient and spouse; the couple standard
        # is the AU total, so compare directly.
        countable = where(receives_ssi, ssi_countable, non_ssi_countable)
        special_needs = person("mn_msa_special_needs_total", period)
        need_standard = person("mn_msa_assistance_standard", period) + where(
            is_couple,
            _ssi_couple_total(person, period.this_year, special_needs),
            special_needs,
        )
        # Section 256D.425 subd. 1 requires income below the standard.
        return where(
            grandfathered, countable < need_standard, countable <= need_standard
        )
