from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.mi.mdhhs.ccap.mi_ccap_provider_type import (
    MICCAPProviderType,
)


class mi_ccap_block_payment(Variable):
    value_type = float
    entity = Person
    unit = USD
    label = "Michigan CDC reimbursement per child per two-week pay period"
    definition_period = MONTH
    defined_for = "mi_ccap_eligible_child"
    reference = (
        # PDF pages 10-12
        "https://mdhhs-pres-prod.michigan.gov/olmweb/ex/BP/Public/BEM/706.pdf#page=10",
    )

    def formula(person, period, parameters):
        # The authorization limits billable hours. The licensed reimbursement
        # can round those hours up to a block above the authorization.
        p = parameters(period).gov.states.mi.mdhhs.ccap
        hourly_rate = person("mi_ccap_hourly_rate", period)
        authorized_hours = person.spm_unit("mi_ccap_authorized_hours", period)
        provider_type = person("mi_ccap_provider_type", period)

        is_exempt = provider_type == MICCAPProviderType.LICENSE_EXEMPT
        counts = where(
            is_exempt,
            p.reported_hours_count.license_exempt,
            p.reported_hours_count.licensed,
        )
        # Use reported weekly care as the billing proxy when available.
        # Another family's weekly entry stores zero weekly hours for a family
        # that enters days a week and hours a day.
        year = period.this_year
        weekly_hours = person("childcare_hours_per_week", year)
        daily_hours = person("childcare_hours_per_day", year)
        days = person("childcare_days_per_week", year)
        reported_hours = where(weekly_hours > 0, weekly_hours, days * daily_hours) * 2
        billed_hours = where(
            counts & (reported_hours > 0),
            min_(reported_hours, authorized_hours),
            authorized_hours,
        )
        if p.eligibility.child_specific_payments:
            billed_hours = where(
                person("mi_ccap_child_in_care", period), billed_hours, 0
            )
        billed_hours = where(
            is_exempt, np.floor(billed_hours + 0.5), np.ceil(billed_hours)
        )

        block_pay = hourly_rate * p.block_hours.tiers.calc(billed_hours)
        exempt_pay = hourly_rate * billed_hours

        return where(
            is_exempt,
            exempt_pay,
            block_pay,
        )
