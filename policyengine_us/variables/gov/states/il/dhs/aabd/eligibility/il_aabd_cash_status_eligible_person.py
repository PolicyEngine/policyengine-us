from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi.eligibility.income._apply_ssi_exclusions import (
    _apply_ssi_exclusions_monthly,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.income._monthly_input import (
    monthly_input,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.resources.deemed._ssi_spouses import (
    _ssi_eligible_apart_from_means,
    ssi_abd_couple,
)
from policyengine_us.variables.gov.states.de.dss.poc.de_poc_countable_income import (
    reported,
)


def _monthly_source(person, period, name):
    # Restore cents at the supplied frequency before dividing annual income.
    supplied = monthly_input(person, period, name)
    if supplied is not None:
        return np.round(supplied.astype(np.float64), 2)
    annual = person(name, period.this_year)
    return np.round(annual.astype(np.float64), 2) / MONTHS_IN_YEAR


def _own_month(person, period, name, combined):
    """The month's own amount of a person whose spouse has no income.

    Monthly entries of the couple's combined amount are this person's
    history if they add up to the person's own yearly amount. Otherwise
    the yearly amount is spread evenly. The second result marks the people
    with such a history.
    """
    average = _monthly_source(person, period, name)
    year = period.this_year
    entered = {
        month: np.rint(person(combined, month).astype(np.float64) * 100)
        for month in year.get_subperiods(MONTH)
        if has_input_for_period(person.simulation, combined, month)
    }
    if not entered:
        return average, np.zeros(person.count, dtype=bool)
    total = np.zeros(person.count)
    for cents in entered.values():
        total = total + cents
    annual = np.rint(person(name, year).astype(np.float64) * 100)
    history = (annual > 0) & (total == annual)
    month = entered.get(period, np.zeros(person.count)) / 100
    return where(history, month, average), history


class il_aabd_county_sheltered_care(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    label = "Qualifying county sheltered care placement for Illinois AABD cash"
    documentation = (
        "Report only a documented county sheltered care placement covered by "
        "the AABD cash exception. General facility residence is insufficient."
    )
    reference = "https://www.dhs.state.il.us/page.aspx?item=15910"


class il_aabd_cash_status_eligible_person(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    defined_for = "il_aabd_non_financial_eligible_person"
    label = "Meets Illinois AABD cash status requirements"
    documentation = (
        "Set takes_up_ssi_if_eligible to false for someone who declines SSI, "
        "has not yet applied or is waiting for a decision. A zero SSI amount "
        "alone does not indicate refusal. The model preserves cash eligibility "
        "for qualifying noncitizens because it lacks SSI denial history. "
        "For someone who declines SSI and whose spouse has no income, enter "
        "the person's annual employment_income or pension and the monthly "
        "amounts as ssi_marital_earned_income or ssi_marital_unearned_income. "
        "The monthly amounts count if they add up to the corresponding annual "
        "amount. Net self-employment earnings stay averaged over the year. A "
        "person with both wages and a business keeps averages for all income. "
        "For a blind worker under 65, enter a positive "
        "il_aabd_expense_exemption_person for each month with wages. "
        "Otherwise that month keeps average income. Monthly expenses "
        "do not reduce averaged wages unless the monthly pension amounts "
        "add up to the year. "
        "For the Illinois budget, enter monthly il_aabd_gross_earned_income, "
        "il_aabd_gross_unearned_income and il_aabd_expense_exemption_person."
    )
    reference = (
        "https://www.ilga.gov/documents/legislation/ilcs/documents/030500050K3-1.htm",
        "https://www.ilga.gov/commission/jcar/admincode/089/089001130A00010R.html",
        "https://www.dhs.state.il.us/page.aspx?item=15910",
        "https://www.dhs.state.il.us/page.aspx?item=15911",
        "https://www.ecfr.gov/current/title-20/section-416.1801#p-416.1801(c)",
        "https://www.ecfr.gov/current/title-20/section-416.202#p-416.202(g)",
        "https://www.law.cornell.edu/cfr/text/20/416.420",
        "https://www.law.cornell.edu/cfr/text/20/416.1111",
        "https://www.law.cornell.edu/cfr/text/20/416.1112",
        "https://www.ecfr.gov/current/title-20/section-416.503",
        "https://www.ecfr.gov/current/title-20/section-416.1140",
        "https://secure.ssa.gov/poms.nsf/lnx/0500835300",
    )

    def formula(person, period, parameters):
        receives_ssi = (person("ssi", period) > 0) | person("receives_ssi", period)
        applies_for_ssi = person("takes_up_ssi_if_eligible", period.this_year)
        # Round to whole cents so floating-point residue cannot count as payable SSI.
        payable = np.round(person("ssi_if_takes_up", period).astype(np.float64), 2) > 0
        status = person("immigration_status", period.this_year)
        noncitizen = status != status.possible_values.CITIZEN
        # 20 CFR 416.1801(c), 416.202(g): a joint computation can include
        # a spouse who cannot qualify or who also declines without receipt.
        year = period.this_year
        index = person("ssi_co_resident_spouse_index", year)
        valid = (index >= 0) & (index < person.count)
        spouse = where(valid, index, 0)
        declines = ~receives_ssi & ~applies_for_ssi
        eligible = _ssi_eligible_apart_from_means(person, year)
        arrangement = person("ssi_federal_living_arrangement", period)
        p = parameters(period).gov.ssa.ssi
        couple = person("ssi_couple_computation_applies", period)
        # Beside a spouse who can't qualify, SSI already pays the individual
        # amount, but from the couple's monthly entries as they stand. Test
        # those months below too. This variable is defined only for people who
        # meet SSI's conditions other than income.
        alone = ~couple & ~eligible[spouse] & ssi_abd_couple(person, period)
        alone = alone & (not p.abolish_ssi)
        individual = (
            valid
            & declines
            & ~noncitizen
            & ((couple & payable) | alone)
            & (arrangement == arrangement.possible_values.OWN_HOUSEHOLD)
            & (~eligible[spouse] | declines[spouse])
        )
        if np.any(individual):
            # Only replace the couple test where no spouse income needs
            # deeming. A pooled amount alone cannot establish own income.
            earned = _monthly_source(person, period, "ssi_earned_income")
            unearned = _monthly_source(person, period, "ssi_unearned_income")
            unearned += person(
                "ssi_unearned_income_deemed_from_ineligible_parent_monthly", period
            )
            support = person(
                "ssi_in_kind_support_and_maintenance_monthly", period
            ).astype(np.float64)
            no_spouse_income = (earned[spouse] == 0) & (
                (unearned[spouse] + support[spouse]) == 0
            )
            # 20 CFR 416.1163(d)(1): beside a spouse who can't qualify, only
            # deemed income counts.
            no_spouse_income = no_spouse_income | (
                alone & ~person("is_ssi_spousal_deeming_applies_monthly", period)
            )
            # 20 CFR 416.420 and 416.1111(a) take each month by itself.
            # Net earnings from self-employment stay a yearly average (b).
            business = (person("self_employment_income", year) != 0) | (
                person("sstb_self_employment_income", year) != 0
            )
            # Wages beside a business can't be told apart by month, so that
            # person's other income stays averaged too. The student exclusion
            # is worked out from average wages.
            mixed = business & (person("employment_income", year) > 0)
            student = person(
                "ssi_blind_or_disabled_working_student_exclusion_monthly", period
            )
            wages, wage_history = _own_month(
                person, period, "ssi_earned_income", "ssi_marital_earned_income"
            )
            # 20 CFR 416.1112(c)(8) excludes a blind worker's expenses of
            # earning wages. Without a positive entry for this worker, keep
            # average income for the working month.
            blind = person("is_blind", year) & (
                person("age", year) < p.eligibility.aged_threshold
            )
            name = "il_aabd_expense_exemption_person"
            expenses = where(reported(person, name, period), person(name, period), 0)
            unknown = blind & (wages > 0) & (expenses <= 0)
            earned = where(business | (student > 0) | unknown, earned, wages)
            other, other_history = _own_month(
                person, period, "ssi_unearned_income", "ssi_marital_unearned_income"
            )
            average = _monthly_source(person, period, "ssi_unearned_income")
            unearned += where(mixed | unknown, 0, other - average)
            # The federal support amount already reflects the income month
            # and any lower actual value, but may use the couple ceiling.
            rate = p.amount.individual
            ceiling = rate * p.income.ism.pmv_fbr_fraction + p.income.exclusions.general
            unearned += min_(support, ceiling)
            countable = _apply_ssi_exclusions_monthly(
                max_(earned - student, 0),
                unearned,
                parameters,
                period,
                blind_work_expense=where(
                    blind & (wage_history | other_history) & ~mixed & (student <= 0),
                    max_(expenses, 0),
                    0,
                ),
            )
            # 20 CFR 416.503: even one payable cent bars a refusal.
            payable = where(
                individual & no_spouse_income,
                np.round(rate - countable, 2) > 0,
                payable,
            )
        status = person.spm_unit("il_aabd_institutional_status", period)
        # A unit-level educational placement cannot identify a resident
        # in a multi-person unit. Status C is medical assistance only.
        medical_only = (status == status.possible_values.C) & (
            person.spm_unit.nb_persons() == 1
        )
        sheltered = person("il_aabd_county_sheltered_care", period)
        return ~medical_only & (
            receives_ssi | applies_for_ssi | ~payable | noncitizen | sheltered
        )
