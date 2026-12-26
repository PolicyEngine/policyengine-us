from policyengine_us.model_api import *
from policyengine_us.variables.gov.states._ui_continuing_claims import (
    benefits_already_paid,
)
from policyengine_us.variables.gov.states.ks.dol.unemployment_insurance._benefit_year import (
    continues_last_years_claim,
    read_last_year,
)


class ks_ui_benefits_already_paid(Variable):
    documentation = """
    What Kansas paid on the claim's benefit year before January 1 of this year.
    The law entitles a claimant "during any benefit year to a total amount of
    benefits" (K.S.A. 44-704(g)), so ks_ui takes this off the maximum benefit
    amount. It is zero for a claim that begins this year, or whose
    unemployment_insurance_benefit_year_start_day is blank.

    For a claim that began earlier, with a negative start day, it is the amount
    entered in ks_ui_benefits_already_paid_reported. If none is entered, it is
    the model's own Kansas benefit for the year before, when that year's inputs
    describe the same claim. They do if the two start days are less than 52
    weeks apart, because a benefit year lasts "one full year" and the next one
    begins on the Sunday of the week of the next claim (44-703(d)). Enter the
    day, the state and weeks_unemployed for both years. If last year has zero
    weeks, and no ks_ui above zero entered, it describes no claim. The zero can be
    a blank, because a blank reads as zero once anybody in the simulation has weeks
    entered for that year. Last year's day reads as January 1 if it is blank. Then
    that year's inputs describe the same claim only if two things hold. These are
    the same in both years: ks_ui_high_quarter_wages, ks_ui_base_period_wages,
    ks_ui_quarters_with_wages and the claim history. That includes
    unemployment_insurance_insured_wages_since_prior_benefit_year: if it is lower
    this year than last year, last year describes an older claim. And
    weeks_unemployed gives last year no more weeks than there are from the claim's
    first day to January 1, rounded up. More weeks belong to an older claim. If
    both hold, the model works last year's benefit out with the amounts of the
    claim's own first day. A payment entered in ks_ui without last year's wages
    also counts, if this year's inputs give no earlier benefit year. But with an
    amount above zero in ks_ui_benefits_already_paid_reported for last year, that
    year describes an older claim, because this one was not paid before last
    January 1. If the year before is not entered either, or describes another
    claim, it is zero, and ks_ui says what the claim gets.
    """

    value_type = float
    entity = Person
    label = "Kansas UI paid on the claim before this year"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.KS
    reference = (
        "https://www.ksrevisor.gov/statutes/chapters/ch44/044_007_0004.html",
        "https://www.ksrevisor.gov/statutes/chapters/ch44/044_007_0003.html",
    )

    def formula(person, period, parameters):
        return benefits_already_paid(
            person,
            period,
            continues_last_years_claim(person, period),
            read_benefit=lambda claims: read_last_year(
                person, period, parameters, "ks_ui", claims
            ),
            already_paid="ks_ui_benefits_already_paid",
            entered="ks_ui_benefits_already_paid_reported",
        )
