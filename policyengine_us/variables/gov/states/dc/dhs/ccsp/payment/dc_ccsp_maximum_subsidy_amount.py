from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.dc.dhs.ccsp.payment.dc_ccsp_child_category import (
    DCCCSPChildCategory,
)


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
        # Use the model's fallback before the published FY24 schedule.
        rates = parameters(period).gov.states.dc.dhs.ccsp.reimbursement_rates
        return _maximum_subsidy_amount(person, period, rates.DEVELOPING)

    def formula_2023_10_01(person, period, parameters):
        ccsp = parameters(period).gov.states.dc.dhs.ccsp
        designation = person("dc_ccsp_provider_capital_quality_designation", period)
        return _maximum_subsidy_amount(
            person,
            period,
            ccsp.reimbursement_rates[designation],
            ccsp.qin_minimum_daily_reimbursement,
        )


def _maximum_subsidy_amount(person, period, rates, qin_minimum=None):
    childcare_provider = person("dc_ccsp_childcare_provider_category", period)
    child_category = person("dc_ccsp_child_category", period)
    schedule_type = person("dc_ccsp_schedule_type", period)
    daily_rate = rates[childcare_provider][child_category][schedule_type]
    if qin_minimum is not None:
        participates_in_qin = person("dc_ccsp_provider_participates_in_qin", period)
        infant_or_toddler = (
            child_category == DCCCSPChildCategory.INFANT_AND_TODDLER
        ) | (child_category == DCCCSPChildCategory.INFANT_AND_TODDLER_SPECIAL_NEEDS)
        # A zero in the schedule marks a combination without a published rate.
        applies_qin_minimum = participates_in_qin & infant_or_toddler & (daily_rate > 0)
        daily_rate = where(
            applies_qin_minimum,
            max_(daily_rate, qin_minimum[childcare_provider]),
            daily_rate,
        )
    attending_days_per_month = person(
        "childcare_attending_days_per_month", period.this_year
    )
    return daily_rate * max_(attending_days_per_month, 0)
