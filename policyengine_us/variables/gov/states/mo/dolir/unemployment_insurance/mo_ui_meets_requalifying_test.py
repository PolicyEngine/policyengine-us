from policyengine_us.model_api import *


class mo_ui_meets_requalifying_test(Variable):
    documentation = """
    The RSMo § 288.060.4 test for a later benefit year. Wages earned from the
    end of a prior base period to the day the claimant filed an allowed initial
    claim "shall not be available for benefit purposes in a subsequent benefit
    year unless, in addition thereto, such individual has subsequently earned
    either wages for insured work in an amount equal to at least five times his
    or her current weekly benefit amount or wages in an amount equal to at
    least ten times his or her current weekly benefit amount."

    The model applies the test whether or not the earlier year paid anything.
    A claimant with no earlier benefit year, the default, meets it whatever the
    other inputs say. The amount multiplied is the new claim's, so a claimant
    with an earlier year and no new weekly benefit amount fails. Insured pay
    counts toward both multiples, but the two are separate: part of one and
    part of the other is not enough. Amounts are compared in whole cents. mo_ui
    says what to enter, and why a claimant who fails gets no benefits.
    """

    value_type = bool
    entity = Person
    label = "Meets the Missouri UI requalifying test for a later benefit year"
    definition_period = YEAR
    defined_for = StateCode.MO
    reference = "https://revisor.mo.gov/main/OneSection.aspx?bid=33834&section=288.060"

    def formula_2023(person, period, parameters):
        p = parameters(period).gov.states.mo.dolir.unemployment_insurance.eligibility
        # A claimant paid in a benefit year had one, so either input is enough.
        has_prior_benefit_year = person(
            "unemployment_insurance_has_prior_benefit_year", period
        ) | person("unemployment_insurance_received_in_prior_benefit_year", period)
        new_wba = person("mo_ui_weekly_benefit_amount", period).astype(np.float64)
        insured_wages = person(
            "unemployment_insurance_insured_wages_since_prior_benefit_year", period
        ).astype(np.float64)
        # Insured wages are wages too, for a claimant who entered them alone.
        all_wages = max_(
            insured_wages,
            person(
                "unemployment_insurance_wages_since_prior_benefit_year", period
            ).astype(np.float64),
        )
        insured_wage_cents = np.round(insured_wages * 100).astype(int)
        all_wage_cents = np.round(all_wages * 100).astype(int)
        # Multiply before rounding, so that no rounding error is multiplied.
        insured_threshold = p.requalifying_insured_wba_multiple * new_wba
        any_work_threshold = p.requalifying_any_work_wba_multiple * new_wba
        insured_threshold_cents = np.round(insured_threshold * 100).astype(int)
        any_work_threshold_cents = np.round(any_work_threshold * 100).astype(int)
        has_requalified = (new_wba > 0) & (
            (insured_wage_cents >= insured_threshold_cents)
            | (all_wage_cents >= any_work_threshold_cents)
        )
        return ~has_prior_benefit_year | has_requalified
