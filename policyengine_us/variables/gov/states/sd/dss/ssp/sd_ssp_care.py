from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi.eligibility.status._ssi_age_attainment import (
    ssi_age_reached,
)
from policyengine_us.variables.gov.states._spouses import state_couple_total


class sd_ssp_care(Variable):
    value_type = float
    entity = Person
    label = "South Dakota optional supplemental care payment"
    definition_period = MONTH
    unit = USD
    reference = (
        "https://sdlegislature.gov/Rules/Administrative/67:46:04:10",
        "https://sdlegislature.gov/Rules/Administrative/67:46:04:13",
        "https://sdlegislature.gov/Rules/Administrative/67:46:04:15",
        "https://sdlegislature.gov/Rules/Administrative/67:46:05:30",
        "https://sdlegislature.gov/Rules/Administrative/67:46:05:42",
        "https://sdlegislature.gov/Rules/Administrative/67:46:06:03",
        "https://sdlegislature.gov/Rules/Administrative/67:46:06:09",
        "https://sdlegislature.gov/Rules/Administrative/67:46:06:10",
        "https://sdlegislature.gov/Rules/Administrative/67:46:01:14",
    )
    defined_for = StateCode.SD

    def formula(person, period, parameters):
        p = parameters(period).gov.states.sd.dss.ssp
        resources = person("ssi_countable_resources", period.this_year)
        # ARSD 67:46:04:10(6) and 67:46:05:30 preserve a joint budget when
        # both spouses enter long-term care in the same month, including
        # placement in different rooms or households.
        joint_entry = (
            state_couple_total(
                person,
                period.this_year,
                person("sd_ssp_care_joint_entry", period).astype(int),
            )
            > 1
        )
        single_entry = person("sd_ssp_care_single_entry", period)
        # ARSD 67:46:05:42(7) pools resources in the month one spouse enters care.
        resources = where(
            joint_entry | single_entry,
            state_couple_total(person, period.this_year, resources),
            resources,
        )
        limit = where(joint_entry, p.joint_entry_resource_limit, p.resource_limit)
        immigration = person("immigration_status", period.this_year)
        citizenship = (immigration == immigration.possible_values.CITIZEN) | person(
            "is_ssi_qualified_noncitizen", period.this_year
        )
        # ARSD 67:46:04:13(2) refers a resident whose income would qualify for
        # SSI to apply, and 67:46:01:14 disqualifies one who fails to take
        # advantage of it; a resident over income for SSI need not apply.
        pursues_ssi = person("takes_up_ssi_if_eligible", period.this_year) | (
            person("uncapped_ssi", period) <= 0
        )
        eligible = (
            person("sd_ssp_care_certified", period)
            & person("is_ssi_aged_blind_disabled", period.this_year)
            & ssi_age_reached(person, period, parameters)
            & citizenship
            & (
                np.round(np.asarray(resources, dtype=np.float64) * 100)
                <= np.round(np.asarray(limit, dtype=np.float64) * 100)
            )
            & ~person("is_incarcerated", period)
            & pursues_ssi
        )
        partial_days = person("sd_ssp_care_partial_month_days", period)
        partial_month = (partial_days > 0) & (partial_days < period.days)
        days = where(partial_month, partial_days, period.days)
        cost = max_(person("sd_ssp_approved_care_cost", period), 0)
        setting = person("sd_ssp_care_setting", period)
        foster = setting == setting.possible_values.ADULT_FOSTER_CARE
        # DHS set a monthly rate for full months through 2024. Its later fee
        # schedules set only a daily rate.
        daily_cap = days * p.assisted_living_daily_rate
        monthly_cap = period.days * p.assisted_living_daily_rate
        if hasattr(p, "assisted_living_monthly_rate"):
            monthly_cap = p.assisted_living_monthly_rate
        cap = where(partial_month, daily_cap, monthly_cap)
        cost = where(foster, cost, min_(cost, cap))
        # ARSD 67:46:04:15 makes a resident whose net income exceeds the monthly
        # care rate ineligible. 67:46:06:01 applies this chapter 67:46:04 test
        # before the 67:46:06:09 partial-month rule, so the covered-days charge
        # is scaled to a full month.
        monthly_rate = cost * where(foster, period.days / days, monthly_cap / cap)
        # Care uses gross income, including SSI, before state-approved
        # deductions. Federal SSI's $20/$65 exclusions are not applied.
        own_income = (
            max_(person("ssi_earned_income", period), 0)
            + max_(person("ssi_gross_unearned_income", period), 0)
            + person("ssi", period)
        )
        # ARSD 67:46:04:10(6), applied to the payment by 67:46:06:03: when both
        # spouses enter care in the same month, their combined income is shared
        # equally in that month. The share is taken before each spouse's own
        # deductions (67:46:06:05 to 06:07), following the order of the rules.
        # ARSD 67:46:04:10(7) counts the couple's combined income when
        # only one spouse enters care.
        combined_income = state_couple_total(person, period.this_year, own_income)
        income = where(
            joint_entry,
            combined_income / 2,
            where(single_entry, combined_income, own_income),
        )
        net_income = max_(income - person("sd_ssp_care_income_deductions", period), 0)
        # 67:46:06:09: income is not applied in a partial month unless the
        # recipient died or transferred to another long-term care facility.
        income_not_applied = partial_month & ~person(
            "sd_ssp_care_died_or_transferred", period
        )
        contribution = where(income_not_applied, 0, net_income)
        net_income_cents = np.round(np.asarray(net_income, dtype=np.float64) * 100)
        monthly_rate_cents = np.round(np.asarray(monthly_rate, dtype=np.float64) * 100)
        return (
            eligible
            * (net_income_cents <= monthly_rate_cents)
            * max_(cost - contribution, 0)
        )
