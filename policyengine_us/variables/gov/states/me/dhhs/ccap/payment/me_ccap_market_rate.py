from datetime import date

from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.de.dss.poc.de_poc_countable_income import (
    reported,
)
from policyengine_us.variables.gov.states.me.dhhs.ccap.payment.me_ccap_provider_type import (
    MECCAPProviderType,
)
from policyengine_us.variables.gov.states.me.dhhs.ccap.payment.me_ccap_region import (
    MECCAPRegion,
)
from policyengine_us.variables.gov.states.me.dhhs.ccap.payment.me_ccap_time_category import (
    category_from_hours,
)
from policyengine_us.variables.gov.states.vt.dcf.ccfap.vt_ccfap_child_bill import (
    reports_childcare_charge,
)


def _outside_care(person, period, entered_category):
    """Eligible children entered with zero care hours beside a sibling in care.

    Blank hours, a charge of the child's own, an after-school bill, days of
    attendance or a yes to shares_childcare_bill leave the child's place open.
    """
    year = period.this_year
    child = person("me_ccap_eligible_child", period)
    entered_zero = np.zeros(person.count, dtype=bool)
    shows_care = entered_category | (
        person("childcare_attending_days_per_month", year) > 0
    )
    shows_care |= person("after_school_expenses", year) > 0
    for name in (
        "childcare_hours_per_week",
        "childcare_hours_per_day",
        "childcare_days_per_week",
    ):
        amount = person(name, year)
        entered_zero |= reported(person, name, year) & (amount == 0)
        shows_care |= amount > 0
    charge = person("pre_subsidy_childcare_expenses", year)
    shows_care |= reports_childcare_charge(person, year) & (charge > 0)
    shares = "shares_childcare_bill"
    shows_care |= reported(person, shares, year) & person(shares, year)
    # A sibling can receive care even if too old for assistance.
    return child & entered_zero & ~shows_care & person.spm_unit.any(shows_care)


class me_ccap_market_rate(Variable):
    value_type = float
    entity = Person
    label = "Maine CCAP weekly market rate per child"
    unit = USD
    definition_period = MONTH
    defined_for = "me_ccap_eligible_child"
    reference = (
        "https://www.maine.gov/dhhs/sites/maine.gov.dhhs/files/inline-files/CCAP%20Full%20Rule%208.18.2025_1.pdf#page=25",
        "https://www.maine.gov/dhhs/sites/maine.gov.dhhs/files/inline-files/CCAP%20Full%20Rule%208.18.2025_1.pdf#page=26",
        "https://www.maine.gov/dhhs/sites/maine.gov.dhhs/files/inline-files/CCAP%20Full%20Rule%208.18.2025_1.pdf#page=28",
        "https://www1.maine.gov/dhhs/sites/maine.gov.dhhs/files/inline-files/CCSP%20Rules%2011.26.19.pdf#page=26",
    )
    documentation = """
    From December 2019, a child with zero reported hours or days and no other
    sign of care has no rate when somebody else in the home receives care.
    A child with blank hours and days keeps the part-time default if
    another member of the unit entered a category, otherwise the lowest rate.
    If the child receives care but the hours are unknown, enter the child's
    own positive charge in pre_subsidy_childcare_expenses.
    """

    def formula(person, period, parameters):
        p = parameters(period).gov.states.me.dhhs.ccap.market_rate
        region = person.household("me_ccap_region", period)
        age_group = person("me_ccap_age_group", period)
        time_category = person("me_ccap_time_category", period)
        entered_category = reported(person, "me_ccap_time_category", period)
        if entered_category.any() and not entered_category.all():
            # One entered category replaces the formula for every row.
            # Recover the hours-based categories for people without an entry.
            categories = time_category.possible_values
            calculated = categories.encode(
                category_from_hours(person, period, parameters)
            )
            year = period.this_year
            has_schedule = np.zeros(person.count, dtype=bool)
            for name in (
                "childcare_hours_per_week",
                "childcare_hours_per_day",
                "childcare_days_per_week",
            ):
                has_schedule |= reported(person, name, year) | (person(name, year) > 0)
            recover = ~entered_category & (
                has_schedule | ~person.spm_unit.any(entered_category)
            )
            time_category = categories.encode(where(recover, calculated, time_category))
        provider_type = person("me_ccap_provider_type", period)

        def rate_for(provider_rates):
            if period.start.date < date(2024, 7, 6):
                return select(
                    [
                        region == MECCAPRegion.ANDROSCOGGIN,
                        region == MECCAPRegion.AROOSTOOK,
                        region == MECCAPRegion.CUMBERLAND,
                        region == MECCAPRegion.FRANKLIN,
                        region == MECCAPRegion.HANCOCK,
                        region == MECCAPRegion.KENNEBEC,
                        region == MECCAPRegion.KNOX,
                        region == MECCAPRegion.LINCOLN,
                        region == MECCAPRegion.OXFORD,
                        region == MECCAPRegion.PENOBSCOT,
                        region == MECCAPRegion.PISCATAQUIS,
                        region == MECCAPRegion.SAGADAHOC,
                        region == MECCAPRegion.SOMERSET,
                        region == MECCAPRegion.WALDO,
                        region == MECCAPRegion.WASHINGTON,
                        region == MECCAPRegion.YORK,
                    ],
                    [
                        provider_rates.ANDROSCOGGIN[age_group][time_category],
                        provider_rates.AROOSTOOK[age_group][time_category],
                        provider_rates.CUMBERLAND[age_group][time_category],
                        provider_rates.FRANKLIN[age_group][time_category],
                        provider_rates.HANCOCK[age_group][time_category],
                        provider_rates.KENNEBEC[age_group][time_category],
                        provider_rates.KNOX[age_group][time_category],
                        provider_rates.LINCOLN[age_group][time_category],
                        provider_rates.OXFORD[age_group][time_category],
                        provider_rates.PENOBSCOT[age_group][time_category],
                        provider_rates.PISCATAQUIS[age_group][time_category],
                        provider_rates.SAGADAHOC[age_group][time_category],
                        provider_rates.SOMERSET[age_group][time_category],
                        provider_rates.WALDO[age_group][time_category],
                        provider_rates.WASHINGTON[age_group][time_category],
                        provider_rates.YORK[age_group][time_category],
                    ],
                    default=provider_rates.AROOSTOOK[age_group][time_category],
                )

            return provider_rates[region][age_group][time_category]

        center_rate = rate_for(p.licensed_center)
        family_rate = rate_for(p.licensed_family)
        exempt_rate = rate_for(p.license_exempt)

        rate = select(
            [
                provider_type == MECCAPProviderType.LICENSED_CENTER,
                provider_type == MECCAPProviderType.LICENSED_FAMILY,
                provider_type == MECCAPProviderType.LICENSE_EXEMPT,
            ],
            [
                center_rate,
                family_rate,
                exempt_rate,
            ],
            default=center_rate,
        )
        # 10-148 C.M.R. ch. 6 of November 26, 2019, section 5.A, pays a rate for a
        # child in care. December 2019 is its first full month.
        if period.start.date < date(2019, 12, 1):
            return rate
        return where(_outside_care(person, period, entered_category), 0, rate)
