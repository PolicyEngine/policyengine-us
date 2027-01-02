from policyengine_us.model_api import *
from policyengine_us.tools.parameters import FIRST_MODELED_YEAR
from policyengine_us.variables.gov.ssa.ssi.eligibility.resources.deemed._ssi_spouses import (
    _ssi_eligible_apart_from_means,
    _ssi_spouse_index,
)
from policyengine_us.variables.gov.states.de.dss.poc.de_poc_countable_income import (
    reported,
)
from policyengine_us.variables.gov.usda.snap.income.snap_counts_pay_by_month import (
    entered_pay,
)

# For each monthly entry: the year's pay, SSI's yearly income that holds it,
# and the income in SSI's budget for a month.
PAY = {
    "monthly_employment_income": (
        "employment_income",
        "ssi_earned_income",
        "ssi_marital_earned_income",
    ),
    "monthly_unemployment_compensation": (
        "total_unemployment_compensation",
        "ssi_unearned_income",
        "ssi_marital_unearned_income",
    ),
}
# These states work out a payment for residents at home from a twelfth of the
# year's pay and the month's SSI. They keep the average until their own
# budgets go by the month.
STATES_WITH_OWN_BUDGET = ("AK", "CO", "CT", "IL", "NE", "NH", "OK")
# State payments that do the same, but only for people with one of these
# entries, most of them in certified care.
CARE_SETTINGS = (
    "al_ssp_payment_category",
    "hi_oss_living_arrangement",
    "in_ssp_living_arrangement",
    "ky_ssp_category",
    "md_paa_living_arrangement",
    "mo_ssp_living_arrangement",
    "nc_sa_care_setting",
    "or_ssp_category",
    "vt_aabd_ep_level",
)
CARE_ENTRIES = (
    "is_in_residential_care_facility",
    "oh_rss_certified",
    "sd_ssp_care_certified",
    "va_ag_certified",
)


class ssi_counts_pay_by_month(Variable):
    value_type = bool
    entity = Person
    definition_period = YEAR
    label = "SSI counts wages and unemployment pay in the months received"
    documentation = """
    From the first modeled year, adults who meet SSI's nonfinancial tests
    can use monthly pay if they have no spouse at home and do not pass
    income on to a child under SSI deeming rules. Each positive source of
    wages or unemployment pay needs all twelve entries, matching the year's
    total within a dollar, and must be included in annual SSI income in full.
    The annual average still applies for the student earnings exclusion,
    wages of federal work-study students, wages with pretax premiums, an
    entered yearly ssi_countable_income, counted food or shelter support,
    and state or care payments that combine monthly SSI with average pay.
    """
    reference = (
        "https://www.law.cornell.edu/uscode/text/42/1382#c_1",
        "https://www.law.cornell.edu/cfr/text/20/416.1111",
        "https://www.law.cornell.edu/cfr/text/20/416.1123",
    )

    def formula(person, period, parameters):
        if period.start.year < FIRST_MODELED_YEAR:
            return np.zeros(person.count, dtype=bool)
        entered = {entry: entered_pay(person, period, entry) for entry in PAY}
        counts = np.any(list(entered.values()), axis=0)
        if not np.any(counts):
            return counts
        for entry, (pay, income, _) in PAY.items():
            annual = person(pay, period)
            # Pay without its months keeps the average for the whole person.
            counts &= entered[entry] | (annual <= 0)
            # Pretax premiums or a business loss can reduce yearly income
            # without telling us which months to adjust.
            counts &= ~entered[entry] | (person(income, period) >= annual - 1)
        # Business income must not hide the premiums from the test above.
        counts &= ~entered["monthly_employment_income"] | (
            person("pre_tax_health_insurance_premiums", period) <= 1
        )
        # POMS SI 00830.455 leaves federal work-study out of SSI, but the
        # entries don't say which wages come from it.
        counts &= ~person("is_federal_work_study_participant", period) | (
            person("employment_income", period) <= 0
        )
        # An entered yearly amount replaces each month's budget.
        counts &= ~reported(person, "ssi_countable_income", period)

        counts &= _ssi_eligible_apart_from_means(person, period)
        counts &= ~person("is_child", period)
        counts &= _ssi_spouse_index(person, period) < 0
        counts &= ~person("is_ssi_ineligible_parent", period)
        counts &= (
            person(
                "is_ssi_blind_or_disabled_working_student_exclusion_eligible", period
            )
            == 0
        )
        state = person.household("state_code_str", period)
        counts &= ~np.isin(state, STATES_WITH_OWN_BUDGET)
        # Minnesota MSA follows monthly wages, but still averages unemployment.
        mn = state == "MN"
        counts &= ~mn | (
            entered["monthly_employment_income"]
            & (person("total_unemployment_compensation", period) == 0)
        )
        for month in period.get_subperiods(MONTH):
            if np.any(mn & counts):
                # A different household's entry must not complete a missing month.
                counts &= ~mn | reported(person, "monthly_employment_income", month)
            # ssi_in_kind_support_stops dates support using average pay.
            counts &= person("ssi_in_kind_support_and_maintenance_monthly", month) == 0
            for name in CARE_SETTINGS:
                setting = person(name, month)
                counts &= setting == setting.possible_values.NONE
            for name in CARE_ENTRIES:
                counts &= ~person(name, month)
            category = person("ia_ssa_category", month)
            counts &= category == category.possible_values.REGULAR
        if np.any(mn & counts):
            # 20 CFR 416.420(a) and Combined Manual 0022.06 apply November
            # and December wages to January and February of the next year.
            wages = [
                person("monthly_employment_income", month).astype(np.float64)
                for month in period.get_subperiods(MONTH)
            ]
            earlier = sum(wages[:10])
            late = max_(wages[10], wages[11])
            rate = parameters(period).gov.ssa.ssi.amount.individual
            counts &= ~mn | (earlier > 0) | (late > 2 * rate)
        return counts


def ssi_income_in_month(person, period, entry):
    """The month's income in SSI's budget, with the pay of that month in it.

    Other income keeps its twelfth of the year. An amount read from a yearly
    variable for a month is a twelfth already.
    """
    pay, _, income = PAY[entry]
    average = person(income, period)
    entered = entered_pay(person, period.this_year, entry)
    paid = average.astype(float) + person(entry, period) - person(pay, period)
    return where(entered, max_(paid, 0), average)
