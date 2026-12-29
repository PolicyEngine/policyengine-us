from policyengine_us.model_api import *
from policyengine_us.variables.gov.states._ui_prior_weekly_amount import (
    meets_prior_amount_test,
)
from policyengine_us.variables.gov.states.ak.dol.unemployment_insurance.ak_ui_weekly_benefit_amount import (
    continued_repeat_claim,
)


class ak_ui_meets_requalifying_test(Variable):
    value_type = bool
    entity = Person
    label = "Meets the Alaska UI requalifying test for a later benefit year"
    documentation = """
    The AS 23.20.381(g) test for a later benefit year: "An individual may not
    receive benefits under this chapter in two successive benefit years unless
    (1) the individual has performed services, whether or not in "employment"
    as defined in AS 23.20.525, after the beginning of the first benefit year;
    and (2) the individual has earned wages for those services equal to at
    least eight times the individual's weekly benefit amount, excluding an
    allowance for dependents."

    A claimant not paid in the prior benefit year, the default, meets the test
    whatever the other inputs say. The amount multiplied is the prior year's,
    as 8 AAC 85.255(a) directs, not the new claim's. If the earlier amount is missing, use the
    highest maximum in force before this calendar year. If the claim also began
    last year, the test needs the benefits already paid, too, and if some were
    paid, the start day.
    Work need not be covered by unemployment insurance, so the test reads the
    larger of the insured-wages and any-work inputs. Amounts are compared in
    whole cents. ak_ui says what to enter.
    """
    definition_period = YEAR
    defined_for = StateCode.AK
    reference = (
        "https://www.akleg.gov/basis/statutes.asp#23.20.381",
        "https://www.law.cornell.edu/regulations/alaska/8-AAC-85.255",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.ak.dol.unemployment_insurance.eligibility
        paid_in_prior_benefit_year = person(
            "unemployment_insurance_received_in_prior_benefit_year", period
        )
        prior_wba = person("unemployment_insurance_prior_weekly_benefit_amount", period)
        # The any-work input includes insured wages. The larger of the two also
        # covers a claimant who entered insured wages alone.
        pay = max_(
            person("unemployment_insurance_wages_since_prior_benefit_year", period),
            person(
                "unemployment_insurance_insured_wages_since_prior_benefit_year", period
            ),
        )
        maximum = parameters.gov.states.ak.dol.unemployment_insurance.wba.max_amount
        has_requalified = meets_prior_amount_test(
            pay, p.requalifying_wba_multiple, prior_wba, maximum, period.start.year
        )
        # A claim from last year may have used up its benefits. Pay it only if the
        # amount already paid is entered.
        already_paid = person("unemployment_insurance_benefits_already_paid", period)
        continued = continued_repeat_claim(person, period)
        # Pay before this year means that the claim isn't new. Without its start day
        # nothing shows how much of the maximum benefit is left.
        undated = (prior_wba == 0) & ~continued & (already_paid > 0)
        unsettled = undated | (continued & (already_paid < 0))
        return ~paid_in_prior_benefit_year | (has_requalified & ~unsettled)
