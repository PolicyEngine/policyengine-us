from policyengine_us.model_api import *
from policyengine_us.variables.gov.states._spouses import state_couple_total


class sd_ssp_care(Variable):
    value_type = float
    entity = Person
    label = "South Dakota optional supplemental care payment"
    definition_period = MONTH
    unit = USD
    reference = (
        "https://sdlegislature.gov/Rules/Administrative/67:46:04:01",
        "https://sdlegislature.gov/Rules/Administrative/67:46:04:03",
        "https://sdlegislature.gov/Rules/Administrative/67:46:04:06",
        "https://sdlegislature.gov/Rules/Administrative/67:46:04:10",
        "https://sdlegislature.gov/Rules/Administrative/67:46:06:07",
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
    documentation = (
        "Report monthly gross earnings and non-SSI unearned income in "
        "medicaid_ltss_reported_gross_earned_income and "
        "medicaid_ltss_reported_gross_unearned_income. Unreported months "
        "use yearly averages. Supply SSI separately in months when the "
        "actual payment differs from the federal calculation."
    )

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
        # ARSD 67:46:04:15 tests the monthly rate even on a partial stay.
        # Use the provider's full monthly rate when known. Otherwise
        # estimate it from the approved charge for the covered days.
        provider_rate = person("sd_ssp_care_provider_monthly_rate", period)
        monthly_rate = cost * period.days / days
        if (2018, 12, 1) <= period.start < (2025, 1, 1):
            # ARSD 67:46:06:10 uses the monthly provider rate. For a
            # partial stay the approved charge already covers only those
            # days. The regular program also publishes a per diem from
            # July 2023. Do not convert it to a different monthly ceiling.
            full_rate = p.assisted_living_monthly_rate
            charge = min_(cost, full_rate)
            if period.start >= (2023, 7, 1):
                daily_cap = days * p.assisted_living_daily_rate
                cost_cents = np.round(np.asarray(cost, dtype=np.float64) * 100)
                at_daily_rate = partial_month & (
                    cost_cents >= np.round(daily_cap * 100)
                )
                monthly_rate = where(~foster & at_daily_rate, full_rate, monthly_rate)
                charge = where(partial_month, min_(charge, daily_cap), charge)
            cost = where(foster, cost, charge)
            monthly_rate = where(foster, monthly_rate, min_(monthly_rate, full_rate))
            provider_rate = where(foster, provider_rate, min_(provider_rate, full_rate))
        elif period.start >= (2025, 1, 1):
            # The later fee schedules publish only the daily state rate.
            daily_rate = p.assisted_living_daily_rate
            cost = where(foster, cost, min_(cost, days * daily_rate))
            monthly_rate = cost * period.days / days
            provider_rate = where(
                foster, provider_rate, min_(provider_rate, period.days * daily_rate)
            )
        # The actual monthly rate controls eligibility and caps the bill.
        # The state limits above still apply to both.
        monthly_rate = where(provider_rate > 0, provider_rate, monthly_rate)
        cost = min_(cost, monthly_rate)

        # ARSD 67:46:04:06 counts income when received. A reported month
        # (including zero) replaces the annual average for that source.
        def monthly_income(report, annual_source):
            average = max_(person(annual_source, period), 0)
            # A single report can carry forward in Core. Only use it in
            # the reported period. Each person can report zero or omit it.
            holder = person.get_holder(report)
            inputs = holder.get_input_periods(person.simulation.branch_name)
            if period not in inputs and period.this_year not in inputs:
                return average
            amount = person(report, period)
            return where(amount >= 0, amount, average)

        earned = monthly_income(
            "medicaid_ltss_reported_gross_earned_income", "ssi_earned_income"
        )
        unearned = monthly_income(
            "medicaid_ltss_reported_gross_unearned_income", "ssi_gross_unearned_income"
        )
        # ARSD 67:46:04:03(5) excludes the whole irregular amount only
        # when all such receipts together are within the monthly limit.
        irregular = max_(person("sd_ssp_care_irregular_unearned_income", period), 0)
        excluded = where(
            irregular <= p.irregular_unearned_income_limit, min_(irregular, unearned), 0
        )
        own_income = earned + unearned - excluded + person("ssi", period)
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
        # ARSD 67:46:06:07 protects the independent living standard for
        # dependents at home when the recipient has no community spouse.
        size = person("sd_ssp_care_dependent_family_size", period)
        need = p.dependent_need_standard.calc(size)
        dependent_income = max_(person("sd_ssp_care_dependent_income", period), 0)
        allowance = where(
            person("medicaid_ltss_has_community_spouse", period),
            0,
            max_(need - dependent_income, 0),
        )
        deductions = person("sd_ssp_care_income_deductions", period)
        net_income = max_(income - deductions - allowance, 0)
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
