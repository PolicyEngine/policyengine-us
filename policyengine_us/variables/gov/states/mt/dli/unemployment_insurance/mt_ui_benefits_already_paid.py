from policyengine_us.model_api import *
from policyengine_us.variables.gov.states._ui_continuing_claims import (
    benefits_already_paid,
)
from policyengine_us.variables.gov.states.mt.dli.unemployment_insurance._benefit_year_start import (
    continues_last_years_claim,
)


class mt_ui_benefits_already_paid(Variable):
    documentation = """
    What Montana paid on the claim's benefit year before January 1 of this year.
    MCA 39-51-2204 entitles a claimant "during the individual's benefit year to a
    total amount of benefits", so mt_ui takes this off the maximum benefit
    amount. It is zero for a claim that begins this year, or whose
    unemployment_insurance_benefit_year_start_day is blank.

    For a claim that began earlier, with a negative start day, it is the amount
    entered in mt_ui_benefits_already_paid_reported. If none is entered, it is
    the model's own Montana benefit for the year before, when that year's inputs
    describe the same claim. They do if the two start days are less than 52
    weeks apart, because "A subsequent benefit year may not be established in
    Montana until the expiration of the current benefit year" (39-51-201(3)).
    Enter the day, the state and weeks_unemployed for both years. If last year's day
    is blank or zero, nothing shows which claim that year describes, whatever else
    is entered for it. If last year has zero weeks, it describes no claim either.
    The zero can be a blank, because a blank reads as zero once anybody in the
    simulation has weeks entered for that year. If the year before is not entered,
    or describes no claim or another one, the amount is zero, and mt_ui says what the
    claim gets.
    """

    value_type = float
    entity = Person
    label = "Montana UI paid on the claim before this year"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.MT
    reference = (
        "https://mca.legmt.gov/bills/mca/title_0390/chapter_0510/part_0220/section_0040/0390-0510-0220-0040.html",
        "https://mca.legmt.gov/bills/mca/title_0390/chapter_0510/part_0020/section_0010/0390-0510-0020-0010.html",
    )

    def formula(person, period, parameters):
        return benefits_already_paid(
            person,
            period,
            continues_last_years_claim(person, period),
            read_benefit=lambda claims: person("mt_ui", period.last_year),
            already_paid="mt_ui_benefits_already_paid",
            entered="mt_ui_benefits_already_paid_reported",
        )
