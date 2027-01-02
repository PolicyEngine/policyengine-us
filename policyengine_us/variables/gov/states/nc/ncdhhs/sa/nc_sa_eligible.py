from policyengine_us.model_api import *
from policyengine_us.tools.own_entries import entered_values, reported
from policyengine_us.tools.period_branch import get_override_branch
from policyengine_core.periods import period as to_period
from policyengine_us.variables.gov.ssa.ssi.eligibility.status._ssi_age_attainment import (
    _entered_status,
    ssi_age_reached,
)
from policyengine_us.variables.gov.states.nc.ncdhhs.sa.nc_sa_countable_income import (
    has_monthly_age,
    sa_birthday,
)
from policyengine_us.variables.household.demographic.age.age_in_month import (
    each_age_in_month,
)


class nc_sa_eligible(Variable):
    value_type = bool
    entity = Person
    label = "North Carolina Special Assistance eligibility"
    definition_period = MONTH
    defined_for = StateCode.NC
    reference = (
        "https://www.ncleg.gov/EnactedLegislation/Statutes/PDF/BySection/Chapter_108A/GS_108A-41.pdf#page=1",
        # PDF pages 6-7, 40-41, 52, 55, 61, 190-191, 207, 209, 281
        "https://policies.ncdhhs.gov/wp-content/uploads/Special-Assistance-Manual-Rev-June-2026.pdf#page=6",
        # PDF pages 14, 18, 41, 48
        "https://policies.ncdhhs.gov/wp-content/uploads/Special-Assistance-In-Home-Program-Manual-Rev-June-2026.pdf#page=14",
        # 10A NCAC 71P .0603
        "http://reports.oah.state.nc.us/ncac/title%2010a%20-%20health%20and%20human%20services/chapter%2071%20-%20adult%20and%20family%20support/subchapter%20p/subchapter%20p%20rules.pdf#page=11",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.nc.ncdhhs.sa
        setting = person("nc_sa_care_setting", period)
        settings = setting.possible_values
        age = each_age_in_month(person, period)
        in_home = (setting == settings.IN_HOME) | (setting == settings.IN_HOME_ENHANCED)
        adult = age >= p.minimum_adult_age
        age_eligible = adult | (person("is_blind", period.this_year) & ~in_home)
        receives_ssi = (person("ssi", period) > 0) | person("receives_ssi", period)
        # "To be eligible for SA, an individual must be eligible for SSI, or
        # ineligible for SSI solely due to being over income for SSI" (SA-3100
        # I, II.A.6). An applicant whose income would qualify for SSI must apply
        # (SA-3100 I; 10A NCAC 71P .0603(3)), and an SSI denial on other grounds
        # such as resources also denies SA (SA-3110 V.K). Income here is SSI
        # countable income, including deemed spousal income, so an applicant
        # denied SSI for spousal income qualifies (SA-5400 V).
        over_income_for_ssi = person("ssi_amount_if_eligible", period) <= person(
            "ssi_countable_income_monthly", period
        )
        # An SSI recipient automatically meets the categorical, financial and
        # resource requirements (SA-3100 II.B; SA-3200 I.A). An applicant over
        # income for SSI must meet SSI's other requirements "except for income"
        # (SA-3100 II.C), but SA tests only the applicant's own resources: "The
        # budget unit is always one" (SA-3200 I), so SSI's couple and spousal
        # resource rules do not apply. SA-3200 I and SA-3210 IV print the $2,000
        # limit and the $20 and $65 exclusions as SA's own figures; they equal
        # SSI's, so the federal parameters are used and an SSI reform carries
        # over to SA.
        # SA-3110: eligibility starts in the month the applicant reaches 65.
        aged_threshold = parameters(period).gov.ssa.ssi.eligibility.aged_threshold
        year = period.this_year
        annual_age = np.floor(person("age", year))
        birth_month, first = sa_birthday(person, period, aged_threshold, age)
        # Under 20 CFR 416.120(c)(4), a first-day birthday means attainment
        # on the last day of the preceding month, even at monthly age 64.
        month = period.start.month
        early = first & (birth_month == month + 1)
        # SSI exempts joint claims and entered statuses from its timing test.
        # SA-3200 I budgets one person, so use that applicant's own date.
        entered = _entered_status(person, year)
        reached = where(
            (birth_month > 0)
            & (
                person("ssi_claim_is_joint", year)
                | entered
                | (person("social_security_birth_month", year) == 0)
            ),
            month >= birth_month - first,
            ssi_age_reached(person, period, parameters),
        )
        # An age reported on the first of the month can still be 64.
        aged = (reached & ((age >= aged_threshold) | (birth_month == month))) | early
        # Without a birth month, the last reported age of 64 can be the
        # age on the first day of the month of attainment (SA-3110 XII.B).
        undated = (
            (annual_age == aged_threshold)
            & (birth_month == 0)
            & has_monthly_age(person, period)
            & (age < aged_threshold)
        )
        if month == 12:
            aged = aged | undated
        else:
            following = period.offset(1)
            aged = aged | (
                undated
                & has_monthly_age(person, following)
                & (each_age_in_month(person, following) >= aged_threshold)
            )
        # SA-3100 II.A.1. A yearly status can cover disability or blindness
        # throughout the year even when the applicant also turns 65.
        name = "is_ssi_aged_blind_disabled"
        status = person(name, year)
        age_only = (
            reported(person, "is_disabled", year)
            & ~person("is_disabled", year)
            & reported(person, "is_blind", year)
            & ~person("is_blind", year)
        )
        turning = annual_age == aged_threshold
        entered_non_age = (
            entered & status & ((annual_age < aged_threshold) | (turning & ~age_only))
        )
        # SA-3110 X.A (p. 52): SSDI based on disability meets the disability
        # requirement. The case moves to aged at the end of the month the
        # beneficiary turns 65 (p. 281).
        criteria = "meets_ssi_disability_criteria"
        ssdi = person("social_security_disability", year) > 0
        ruled_out = reported(person, criteria, year) & ~person(criteria, year)
        flagged = (
            person("is_disabled", year)
            & ~person("ssi_engaged_in_sga", year)
            & ~ruled_out
        )
        entered_non_age = entered_non_age | (turning & (ssdi | flagged))
        # Core stores this yearly variable under the first month entered.
        # Use the original monthly answers when they differ from that value.
        answers = entered_values(person, name, period)
        if answers is None:
            situation = person.simulation.situation_input or {}
            flat = situation.get(name)
            if isinstance(flat, dict):
                value = next(
                    (v for k, v in flat.items() if to_period(k) == period), None
                )
                if isinstance(value, (list, tuple)):
                    answers = np.tile(
                        np.array(value, dtype=object), person.count // len(value)
                    )
                else:
                    answers = [value] * person.count
        if answers is not None:
            yes = turning & np.array([v is not None and bool(v) for v in answers])
            no = turning & np.array([v is not None and not v for v in answers])
            entered_non_age = (entered_non_age | (yes & ~age_only)) & ~no
            aged &= ~no
            # SSI masks countable income when the stored status is false.
            # Recompute that test for the applicants who reported true here.
            if np.any(yes & ~status):
                branch = get_override_branch(
                    person.simulation,
                    "nc_sa_monthly_status",
                    year,
                    {name: status | yes},
                )
                over_income_for_ssi = where(
                    yes & ~status,
                    branch.person("ssi_amount_if_eligible", period)
                    <= branch.person("ssi_countable_income_monthly", period),
                    over_income_for_ssi,
                )
        aged_blind_disabled = (
            aged
            | entered_non_age
            | person("is_blind", period.this_year)
            | person("is_ssi_disabled", period.this_year)
        )
        immigration_status = person("immigration_status", period.this_year)
        citizen = immigration_status == immigration_status.possible_values.CITIZEN
        immigration_eligible = citizen | person(
            "is_ssi_qualified_noncitizen", period.this_year
        )
        resource_limit = parameters(
            period
        ).gov.ssa.ssi.eligibility.resources.limit.individual
        resources = person("ssi_countable_resources", period.this_year)
        non_ssi_eligible = (
            over_income_for_ssi
            & aged_blind_disabled
            & immigration_eligible
            & (resources <= resource_limit)
        )
        # "If an individual's SA payment when rounded to the nearest lower
        # whole dollar is $0.00, the individual is not eligible" (SA-3220
        # III.C). Read with III.A.4's half-up rounding, this yields the
        # published cutoffs of $1,466.51 and $1,861.51 (II.E) and applies at a
        # lower contracted rate (II.A). The monthly income test still applies
        # when the first payment is prorated without subtracting income (IV.A,
        # IV.D).
        # NOTE: G.S. 108A-41(b)(2) caps countable income at the rate plus the
        # personal needs allowance ("shall not exceed"), which would also admit
        # countable income from $0.49 below that sum up to the sum itself,
        # measured at the published rate. The two readings differ only in a
        # prorated first month, where income is not deducted. The model follows
        # the manual.
        income_eligible = person("nc_sa_full_month_amount", period) >= 1
        return (
            (setting != settings.NONE)
            & age_eligible
            & (receives_ssi | non_ssi_eligible)
            & income_eligible
            & ~person("is_incarcerated", period)
        )
