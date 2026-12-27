from policyengine_us.model_api import *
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
        start_day = person("unemployment_insurance_benefit_year_start_day", period)
        entered_amount = person("mt_ui_benefits_already_paid_reported", period)
        is_entered = entered_amount >= 0
        needs_last_year = continues_last_years_claim(person, period) & ~is_entered
        # Ask for the year before only if someone's claim runs over from it. So the
        # chain of years ends where the claims began.
        if np.any(needs_last_year):
            last_year = period.last_year
            paid_by_model = person("mt_ui", last_year) + person(
                "mt_ui_benefits_already_paid", last_year
            )
        else:
            paid_by_model = 0
        return where(
            is_entered & (start_day < 0),
            entered_amount,
            where(needs_last_year, paid_by_model, 0),
        )
