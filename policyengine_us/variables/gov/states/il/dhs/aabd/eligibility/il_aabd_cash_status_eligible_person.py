from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi.eligibility.income._apply_ssi_exclusions import (
    _apply_ssi_exclusions_monthly,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.income._monthly_input import (
    monthly_input,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.resources.deemed._ssi_spouses import (
    _ssi_eligible_apart_from_means,
)


def _monthly_source(person, period, name):
    # Restore cents at the supplied frequency before dividing annual income.
    supplied = monthly_input(person, period, name)
    if supplied is not None:
        return np.round(supplied.astype(np.float64), 2)
    annual = person(name, period.this_year)
    return np.round(annual.astype(np.float64), 2) / MONTHS_IN_YEAR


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
        "for qualifying noncitizens because it lacks SSI denial history."
    )
    reference = (
        "https://www.ilga.gov/documents/legislation/ilcs/documents/030500050K3-1.htm",
        "https://www.ilga.gov/commission/jcar/admincode/089/089001130A00010R.html",
        "https://www.dhs.state.il.us/page.aspx?item=15910",
        "https://www.dhs.state.il.us/page.aspx?item=15911",
        "https://www.ecfr.gov/current/title-20/section-416.1801#p-416.1801(c)",
        "https://www.ecfr.gov/current/title-20/section-416.202#p-416.202(g)",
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
        individual = (
            valid
            & declines
            & ~noncitizen
            & payable
            & person("ssi_couple_computation_applies", period)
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
            # The federal support amount already reflects the income month
            # and any lower actual value, but may use the couple ceiling.
            p = parameters(period).gov.ssa.ssi
            rate = p.amount.individual
            ceiling = rate * p.income.ism.pmv_fbr_fraction + p.income.exclusions.general
            unearned += min_(support, ceiling)
            student = person(
                "ssi_blind_or_disabled_working_student_exclusion_monthly", period
            )
            countable = _apply_ssi_exclusions_monthly(
                max_(earned - student, 0), unearned, parameters, period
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
