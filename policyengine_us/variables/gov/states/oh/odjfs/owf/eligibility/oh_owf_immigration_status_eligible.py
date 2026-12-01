from policyengine_us.model_api import *


class oh_owf_immigration_status_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Meets Ohio Works First citizenship or immigration requirements"
    definition_period = MONTH
    defined_for = StateCode.OH
    documentation = (
        "The formula uses annual immigration status and years since entry or "
        "status grant. For a determination based on exact dates or facts those "
        "inputs do not capture, supply oh_owf_immigration_status_eligible_override "
        "for the month. "
        "Examples include continuous residence after entry before August 22, "
        "1996, military exceptions, and statuses outside the immigration enum."
    )
    reference = (
        "https://codes.ohio.gov/ohio-administrative-code/rule-5101:1-2-30",  # (A)-(B)
        "https://codes.ohio.gov/assets/laws/administrative-code/authenticated/5101/1/2/5101$1-2-30_20160403.pdf#page=3",
    )

    def formula(person, period, parameters):
        year = period.this_year
        status = person("immigration_status", year)
        statuses = status.possible_values
        limited_status = (
            (status == statuses.REFUGEE)
            | (status == statuses.ASYLEE)
            | (status == statuses.DEPORTATION_WITHHELD)
            | (status == statuses.CUBAN_HAITIAN_ENTRANT)
        )
        years_since_entry_or_grant = person("years_since_us_entry", year)
        # Ohio uses the same credited quarters as the existing SNAP input.
        quarters = person("snap_alien_qualifying_quarters", year)
        permanent_resident_eligible = (status == statuses.LEGAL_PERMANENT_RESIDENT) & (
            quarters >= 40
        )
        eligible_from_annual_inputs = (
            (status == statuses.CITIZEN)
            | (limited_status & (years_since_entry_or_grant < 5))
            | permanent_resident_eligible
        )
        determination = person("oh_owf_immigration_status_eligible_override", period)
        outcomes = determination.possible_values
        return where(
            determination == outcomes.UNSPECIFIED,
            eligible_from_annual_inputs,
            determination == outcomes.ELIGIBLE,
        )
