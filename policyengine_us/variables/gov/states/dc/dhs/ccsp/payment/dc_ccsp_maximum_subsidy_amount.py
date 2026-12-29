from policyengine_us.model_api import *


class dc_ccsp_maximum_subsidy_amount(Variable):
    value_type = float
    entity = Person
    label = "DC Child Care Subsidy Program (CCSP) maximum subsidy amount per child"
    unit = USD
    reference = (
        "https://osse.dc.gov/sites/default/files/dc/sites/osse/publication/attachments/DC%20Child%20Care%20Subsidy%20Program%20Policy%20Manual.pdf#page=39",
        "https://osse.dc.gov/sites/default/files/dc/sites/osse/documents/FY27%20Subsidy%20Reimbursement%20Rates%20English_10.1.2026.pdf",
    )
    definition_period = MONTH
    # dc_ccsp sums this over every SPM unit member, so it is gated on the
    # eligible child rather than on residence: an adult or an over-age child
    # with authorized days of care would otherwise add to the subsidy.
    defined_for = "dc_ccsp_eligible_child"

    def formula(person, period, parameters):
        p = parameters(period).gov.states.dc.dhs.ccsp
        designation = person("dc_ccsp_provider_capital_quality_designation", period)
        childcare_provider = person("dc_ccsp_childcare_provider_category", period)
        child_category = person("dc_ccsp_child_category", period)
        schedule_type = person("dc_ccsp_schedule_type", period)
        published_rate = p.reimbursement_rates[designation][childcare_provider][
            child_category
        ][schedule_type]
        # Facilities in the Quality Improvement Network get at least a set daily
        # rate for infants and toddlers. A zero in the rate table marks care with
        # no published rate, so the minimum leaves it at zero.
        categories = child_category.possible_values
        infant_or_toddler = (child_category == categories.INFANT_AND_TODDLER) | (
            child_category == categories.INFANT_AND_TODDLER_SPECIAL_NEEDS
        )
        has_minimum_rate = (
            person("dc_ccsp_provider_participates_in_qin", period)
            & infant_or_toddler
            & (published_rate > 0)
        )
        minimum_rate = p.qin_minimum_daily_reimbursement[childcare_provider]
        daily_rate = where(
            has_minimum_rate, max_(published_rate, minimum_rate), published_rate
        )
        attending_days_per_month = person(
            "childcare_attending_days_per_month", period.this_year
        )
        return daily_rate * attending_days_per_month
