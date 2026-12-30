from policyengine_us.model_api import *


class mt_tanf_demographic_eligible_person(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    label = "Eligible person for Montana Temporary Assistance for Needy Families (TANF) based on demographics"
    documentation = (
        "Pregnancy alone qualifies from the third month before the expected month of birth. "
        "Month 9 represents the expected month of birth. If no positive "
        "current_pregnancy_month is reported for the year, the model assumes "
        "a pregnant person meets this condition. "
        "is_in_foster_care stands for a placement "
        "that pays foster care and isn't a temporary absence; leave it false "
        "for an unpaid or temporary placement."
    )
    reference = (
        "https://www.law.cornell.edu/regulations/montana/Mont-Admin-r-37.78.206",
        "https://www.law.cornell.edu/regulations/montana/Mont-Admin-r-37.78.208",
        "https://dphhs.mt.gov/HCSD/tanf",
        # PDF pages 1-2, 4
        "https://dphhs.mt.gov/assets/hcsd/tanfmanual/TANF201107012021.pdf#page=1",
    )
    defined_for = StateCode.MT

    def formula(person, period, parameters):
        return _demographic_eligible(
            person, period, person("is_pregnant", period.this_year)
        )

    def formula_2015_01_01(person, period, parameters):
        p = parameters(period).gov.states.mt.dhs.tanf
        month = person("current_pregnancy_month", period)
        # An annual read of this integer uses December alone. Sum all months
        # so a zero after birth differs from a year with no reported month.
        month_entered = (
            person("current_pregnancy_month", period.this_year, options=[ADD]) > 0
        )
        due_soon = person("is_pregnant", period.this_year) & (
            ~month_entered | (month >= p.pregnancy_month)
        )
        in_foster_care = person("is_in_foster_care", period)
        return _demographic_eligible(person, period, due_soon, ~in_foster_care)


def _demographic_eligible(person, period, due_soon, child_counts=True):
    tanf_eligible_child = person("mt_tanf_eligible_child", period)
    related_to_head_or_spouse = person("is_related_to_head_or_spouse", period.this_year)
    immigration_status_eligible = person(
        "mt_tanf_immigration_status_eligible_person", period
    )

    # TANF 201-1 counts an otherwise eligible child on SSI for relatives'
    # eligibility, while excluding the child from the payment.
    receives_ssi = (person("ssi", period) > 0) | person("receives_ssi", period)
    return (due_soon & immigration_status_eligible) | (
        tanf_eligible_child
        & related_to_head_or_spouse
        & child_counts
        & (immigration_status_eligible | receives_ssi)
    )
