from policyengine_us.model_api import *


class nc_sa(Variable):
    value_type = float
    entity = Person
    label = "North Carolina State-County Special Assistance"
    definition_period = MONTH
    unit = USD
    defined_for = "nc_sa_eligible"
    reference = (
        "https://www.ncleg.gov/EnactedLegislation/SessionLaws/HTML/2011-2012/SL2012-142.html",
        "https://policies.ncdhhs.gov/wp-content/uploads/daas-18-02-sa-ih-cola-2018.pdf#page=2",
        "https://policies.ncdhhs.gov/wp-content/uploads/SAIH-CM-MANUAL-CHANGE-NOTICE-3_17_23-1.pdf#page=1",
        # PDF pages 207-210
        "https://policies.ncdhhs.gov/wp-content/uploads/Special-Assistance-Manual-Rev-June-2026.pdf#page=207",
        # PDF pages 42-43
        "https://policies.ncdhhs.gov/wp-content/uploads/Special-Assistance-In-Home-Program-Manual-Rev-June-2026.pdf#page=42",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.nc.ncdhhs.sa
        days = person("nc_sa_partial_month_days", period)
        partial_month = (days > 0) & (days < period.days)
        # For the first partial month, income is not deducted and the full
        # personal-needs allowance is added after prorating the rate
        # (SA-3220 IV.A).
        # Work in whole cents so that a per diem or total ending in exactly
        # half a cent or half a dollar rounds up.
        rate = person("nc_sa_rate", period)
        rate_cents = np.floor(rate.astype(np.float64) * 100 + 0.5)
        daily_cents = np.floor(rate_cents / period.days + 0.5)
        allowance_cents = np.floor(p.personal_needs_allowance * 100 + 0.5)
        partial = np.floor((daily_cents * days + allowance_cents) / 100 + 0.5)
        payment = where(
            partial_month, partial, person("nc_sa_full_month_amount", period)
        )
        if p.in_home.uses_facility_schedule:
            return payment
        setting = person("nc_sa_care_setting", period)
        settings = setting.possible_values
        at_home = (setting == settings.IN_HOME) | (setting == settings.IN_HOME_ENHANCED)
        # A local assessment could authorize less than the standard payment.
        adjusted = person("nc_sa_in_home_adjusted_payment", period)
        return where(at_home & (adjusted > 0), min_(payment, adjusted), payment)
