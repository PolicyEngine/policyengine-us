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
    day, the state and weeks_unemployed for both years. If last year's day is blank or
    zero, nothing shows which claim that year describes, whatever else is entered for
    it. If last year has zero weeks, it describes no claim either. The zero can be a
    blank, because a blank reads as zero once anybody
    in the simulation has weeks entered for that year. Without weeks, a payment entered
    in ks_ui for last year counts if last year has no ks_ui_gross_weekly_earnings. It
    then counts as full payments. With earnings and no weeks out of work,
    a consistent ks_ui_weeks_already_paid_reported this year also establishes
    the count for last year's entered payment. If prior earnings are unknown,
    supply actual dollars as well as paid weeks. Entering zero in last year's
    ks_ui means nothing was paid, as does entering zero this year in
    ks_ui_benefits_already_paid_reported. Without either entry, the model
    works out last year's payment from that year's weeks and wages. If the
    year before is not entered, or describes no claim or another one, the amount is zero,
    and ks_ui says what the claim gets.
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
